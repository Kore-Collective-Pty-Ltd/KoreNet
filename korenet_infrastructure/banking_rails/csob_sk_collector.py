"""
ČSOB Slovakia inbound collection over SFTP.

Downloads camt.053 / MT940 statements and pain.002 status reports from the bank
inbound directory. Read-only by construction.

Security controls, matched to the ones enforced in ``KoreSshDelivery.Module``:

- **Host key pinned.** The server key is compared in constant time against
  ``CSOB_SK_SFTP_HOST_KEY_SHA256``. A mismatch raises and collection stops; the
  pin is never updated to whatever the server now presents.
- **No anonymous auth.** Password or private key, nothing else. Absence fails
  closed rather than attempting an unauthenticated session.
- **No remote mutation.** This module lists and downloads. It never writes,
  renames, moves or deletes on the bank server — an archive/acknowledge step
  that destroys the bank's copy belongs behind the runbook gate, not here.
- **No silent empty result.** An unreadable directory raises. A collection that
  genuinely found nothing returns an empty tuple and says so.
"""

from __future__ import annotations

import base64
import fnmatch
import hashlib
import hmac
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol, Sequence, Tuple

from .csob_sk_connector import CSOB_SK_BIC, CsobSkConfigurationError, CsobSkH2HConfig

logger = logging.getLogger("KoreNet.BankingRails.CsobSk.Collector")

#: Filename patterns the bank writes into the inbound directory.
STATEMENT_PATTERNS = ("*.xml", "*.camt*", "*.sta", "*.940", "*.MT940")
STATUS_PATTERNS = ("*pain.002*", "*.002", "*STATUS*")

#: Refuse absurdly large files rather than pulling them into memory.
MAX_FILE_BYTES = 32 * 1024 * 1024


class HostKeyMismatch(RuntimeError):
    """The server presented a key that is not the pinned one."""


class CollectionError(RuntimeError):
    """Inbound collection could not complete."""


class SftpLike(Protocol):
    """The subset of an SFTP client this module uses. Read-only."""

    def listdir(self, path: str) -> List[str]: ...

    def open(self, path: str, mode: str = "r") -> Any: ...

    def stat(self, path: str) -> Any: ...


@dataclass(frozen=True)
class CollectedFile:
    """One downloaded bank file, with the hash that identifies it."""

    name: str
    remote_path: str
    content: bytes
    sha256: str
    size: int
    collected_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "remotePath": self.remote_path,
            "sha256": self.sha256,
            "size": self.size,
            "collectedAt": self.collected_at,
            "bic": CSOB_SK_BIC,
        }


def normalise_pin(fingerprint: str) -> str:
    """Strip the ``SHA256:`` prefix and base64 padding for comparison."""
    return re.sub(r"^SHA256:", "", (fingerprint or "").strip()).rstrip("=")


def host_key_fingerprint(key_bytes: bytes) -> str:
    """Base64 SHA-256 of a wire-format host key — the ``SHA256:`` form."""
    return base64.b64encode(hashlib.sha256(key_bytes).digest()).decode().rstrip("=")


def verify_host_key(expected: str, presented_key_bytes: bytes) -> str:
    """
    Constant-time host key check.

    Returns the presented fingerprint on success; raises :class:`HostKeyMismatch`
    otherwise. An empty pin is a configuration error, never an implicit allow.
    """
    expected_norm = normalise_pin(expected)
    if not expected_norm:
        raise CsobSkConfigurationError(
            "CSOB_SK_SFTP_HOST_KEY_SHA256 is required; an unpinned SSH session "
            "cannot be distinguished from an intercepted one"
        )
    presented = host_key_fingerprint(presented_key_bytes)
    if not hmac.compare_digest(expected_norm, presented):
        raise HostKeyMismatch(
            f"host key mismatch: pinned SHA256:{expected_norm} but server "
            f"presented SHA256:{presented}"
        )
    return presented


def _matches(name: str, patterns: Sequence[str]) -> bool:
    lowered = name.lower()
    return any(fnmatch.fnmatch(lowered, p.lower()) for p in patterns)


def select_files(names: Sequence[str], patterns: Sequence[str]) -> Tuple[str, ...]:
    """Filter a directory listing, ignoring dotfiles and partial uploads."""
    chosen = [
        n
        for n in names
        if not n.startswith(".")
        and not n.lower().endswith((".tmp", ".part", ".filepart", ".writing"))
        and _matches(n, patterns)
    ]
    return tuple(sorted(chosen))


class CsobSkSftpCollector:
    """
    Read-only inbound collector.

    The SFTP client is injected so the collection logic is testable without a
    live bank connection, and so the transport can later be swapped for
    ``KoreSshDelivery.Module`` without touching this logic.
    """

    def __init__(self, config: CsobSkH2HConfig, sftp: SftpLike) -> None:
        self._config = config
        self._sftp = sftp

    def collect_statements(self) -> Tuple[CollectedFile, ...]:
        return self._collect(self._config.inbound_dir, STATEMENT_PATTERNS)

    def collect_status_reports(self) -> Tuple[CollectedFile, ...]:
        return self._collect(self._config.ack_dir, STATUS_PATTERNS)

    def _collect(
        self, directory: str, patterns: Sequence[str]
    ) -> Tuple[CollectedFile, ...]:
        if not directory:
            raise CsobSkConfigurationError(
                "inbound directory is not configured; refusing to guess a path "
                "on the bank server"
            )
        try:
            names = self._sftp.listdir(directory)
        except Exception as exc:
            raise CollectionError(
                f"cannot list {directory!r} on the bank server: {type(exc).__name__}"
            ) from exc

        collected: List[CollectedFile] = []
        for name in select_files(names, patterns):
            remote_path = f"{directory.rstrip('/')}/{name}"
            content = self._download(remote_path)
            collected.append(
                CollectedFile(
                    name=name,
                    remote_path=remote_path,
                    content=content,
                    sha256=hashlib.sha256(content).hexdigest(),
                    size=len(content),
                )
            )
        logger.info(
            '{"eventType":"CsobSkInboundCollected","directory":"%s","fileCount":%d}',
            directory,
            len(collected),
        )
        return tuple(collected)

    def _download(self, remote_path: str) -> bytes:
        try:
            size = int(getattr(self._sftp.stat(remote_path), "st_size", 0) or 0)
        except Exception as exc:
            raise CollectionError(
                f"cannot stat {remote_path!r}: {type(exc).__name__}"
            ) from exc
        if size > MAX_FILE_BYTES:
            raise CollectionError(
                f"{remote_path!r} is {size} bytes, above the {MAX_FILE_BYTES} limit"
            )
        try:
            with self._sftp.open(remote_path, "rb") as handle:
                content = handle.read()
        except Exception as exc:
            raise CollectionError(
                f"cannot read {remote_path!r}: {type(exc).__name__}"
            ) from exc
        if size and len(content) != size:
            raise CollectionError(
                f"{remote_path!r} short read: expected {size} bytes, got {len(content)}; "
                "treating as a partial upload rather than a complete bank file"
            )
        return content


def open_pinned_sftp(config: CsobSkH2HConfig, *, timeout: int = 30):
    """
    Open a paramiko SFTP session with the host key pinned.

    Kept separate from :class:`CsobSkSftpCollector` so the collection logic has
    no hard dependency on paramiko and stays unit-testable.
    """
    try:
        import paramiko
    except ImportError as exc:
        raise CollectionError(
            "paramiko is required for ČSOB SK inbound collection"
        ) from exc

    config.validate()
    if not (config.password_present or config.private_key_present):
        raise CsobSkConfigurationError(
            "no SFTP credential available; anonymous authentication is refused"
        )

    import os

    transport = paramiko.Transport((config.sftp_host, config.sftp_port))
    transport.start_client(timeout=timeout)
    verify_host_key(config.host_key_sha256, transport.get_remote_server_key().asbytes())

    private_key = os.environ.get("CSOB_SK_SFTP_PRIVATE_KEY", "")
    if private_key:
        import io

        passphrase = os.environ.get("CSOB_SK_SFTP_PRIVATE_KEY_PASSPHRASE") or None
        key = paramiko.RSAKey.from_private_key(io.StringIO(private_key), passphrase)
        transport.auth_publickey(config.sftp_username, key)
    else:
        transport.auth_password(
            config.sftp_username, os.environ.get("CSOB_SK_SFTP_PASSWORD", "")
        )

    if not transport.is_authenticated():
        raise CollectionError("SFTP authentication failed")
    return paramiko.SFTPClient.from_transport(transport), transport

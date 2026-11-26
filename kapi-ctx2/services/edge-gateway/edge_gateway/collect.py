"""Inbound bank-file collection for the edge-gateway.

Reuses the ČSOB collector primitives (pinned host key, no anonymous auth,
partial-read refusal, no remote mutation). Per-bank configuration is generic
``<BANK_KEY>_*`` env so every edge pod uses the same image.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional, Tuple

from korenet_infrastructure.banking_rails.csob_sk_collector import (
    CollectedFile,
    CollectionError,
    HostKeyMismatch,
    collect_matching_files,
    verify_host_key,
)

from .config import EdgeConfig, EdgeConfigError

logger = logging.getLogger("edge-gateway.collect")

#: File patterns each bank writes to its inbound directory.
STATEMENT_PATTERNS = (
    "*.sta",
    "*.940",
    "*MT940*",
    "*.mt940",
    "*camt.053*",
    "*camt053*",
    "*camt.052*",
    "*camt052*",
)
STATUS_PATTERNS = (
    "*pain.002*",
    "*pain002*",
    "*pacs.002*",
    "*pacs002*",
    "*.ack",
    "*.rej",
    "*MT910*",
    "*MT900*",
    "*camt.054*",
    "*camt054*",
)


@dataclass(frozen=True)
class CollectionOutcome:
    statements: Tuple[CollectedFile, ...]
    statuses: Tuple[CollectedFile, ...]


def open_pinned_sftp(cfg: EdgeConfig, *, timeout: int = 30):
    """paramiko SFTP session with the bank's pinned host key. Fail-closed."""
    try:
        import io
        import os

        import paramiko
    except ImportError as exc:
        raise CollectionError("paramiko is required for inbound collection") from exc

    sftp_cfg = cfg.sftp
    missing = sftp_cfg.missing_fields()
    if missing:
        raise EdgeConfigError(
            "bank collection config incomplete; missing: " + ", ".join(missing)
        )

    transport = paramiko.Transport((sftp_cfg.host, sftp_cfg.port))
    transport.start_client(timeout=timeout)
    verify_host_key(
        sftp_cfg.host_key_sha256, transport.get_remote_server_key().asbytes()
    )

    private_key = os.environ.get(f"{sftp_cfg.bank_key}_SFTP_PRIVATE_KEY", "")
    if private_key:
        passphrase = (
            os.environ.get(f"{sftp_cfg.bank_key}_SFTP_PRIVATE_KEY_PASSPHRASE")
            or None
        )
        key = paramiko.RSAKey.from_private_key(io.StringIO(private_key), passphrase)
        transport.auth_publickey(sftp_cfg.username, key)
    else:
        transport.auth_password(
            sftp_cfg.username,
            os.environ.get(f"{sftp_cfg.bank_key}_SFTP_PASSWORD", ""),
        )

    if not transport.is_authenticated():
        raise CollectionError(f"{cfg.bank_key} SFTP authentication failed")
    return paramiko.SFTPClient.from_transport(transport), transport


def collect_once(cfg: EdgeConfig) -> CollectionOutcome:
    """One read-only sweep of the bank inbound + ack directories."""
    sftp, transport = open_pinned_sftp(cfg)
    try:
        statements = collect_matching_files(
            sftp, cfg.sftp.inbound_dir, STATEMENT_PATTERNS
        )
        statuses = collect_matching_files(
            sftp, cfg.sftp.ack_dir, STATUS_PATTERNS
        )
        return CollectionOutcome(statements=statements, statuses=statuses)
    finally:
        try:
            sftp.close()
        except Exception:
            pass
        try:
            transport.close()
        except Exception:
            pass


__all__ = [
    "CollectionOutcome",
    "CollectedFile",
    "CollectionError",
    "HostKeyMismatch",
    "collect_once",
    "open_pinned_sftp",
]

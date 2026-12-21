"""
Standard Bank (SBZAZAJJ) statement collector.

Deliberately narrow: this collects statements. It does not pay, and it does not
guess where Standard Bank lives.

Endpoint honesty
----------------
Every Standard Bank host previously recorded in this estate is NXDOMAIN
(``api.standardbank.co.za``, ``identity.standardbank.co.za``,
``standardbank.bank.korenet.cloud``). The only hosts that resolve are KoreNet's
own ingress. A collector pointed at a guessed host produces green pods and an
empty subscription while appearing to be a working bank rail, so there is **no
default host here**: ``STANDARD_BANK_SFTP_HOST`` must come from Standard Bank's
onboarding pack or the collector fails closed.

Transport controls match the ČSOB rail: the SSH host key is pinned and verified
before authentication, anonymous auth is refused, and a short read is treated as
a partial upload rather than a complete bank file.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .csob_sk_collector import (
    CollectedFile,
    CollectionError,
    HostKeyMismatch,
    SftpLike,
    collect_matching_files,
    host_key_fingerprint,
    normalise_pin,
    select_files,
    verify_host_key,
)

logger = logging.getLogger("KoreNet.BankingRails.StandardBank.Collector")

STANDARD_BANK_BIC = "SBZAZAJJ"
STANDARD_BANK_NAME = "The Standard Bank of South Africa Limited"
STANDARD_BANK_COUNTRY = "ZA"
STANDARD_BANK_CURRENCY = "ZAR"

#: Statement and status file patterns. MT940 is the common SA format; camt.053
#: is accepted where the bank publishes ISO 20022.
STATEMENT_PATTERNS: Tuple[str, ...] = (
    "*.sta",
    "*.940",
    "*MT940*",
    "*camt.053*",
    "*camt053*",
)
STATUS_PATTERNS: Tuple[str, ...] = ("*pain.002*", "*pain002*", "*.ack", "*.rej")

_SHA256_B64_RE_HINT = "base64 SHA-256 host-key fingerprint"


class StandardBankConfigurationError(RuntimeError):
    """Bank-issued Standard Bank transfer configuration is absent or incomplete."""


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


@dataclass(frozen=True)
class StandardBankCollectorConfig:
    """Bank-issued file-transfer parameters. Every value comes from Key Vault."""

    sftp_host: str
    sftp_port: int
    sftp_username: str
    host_key_sha256: str
    inbound_dir: str
    ack_dir: str
    account_identifier: str
    account_name: str
    password_present: bool
    private_key_present: bool
    enabled: bool

    @classmethod
    def from_env(cls) -> "StandardBankCollectorConfig":
        raw_port = _env("STANDARD_BANK_SFTP_PORT") or "22"
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise StandardBankConfigurationError(
                f"STANDARD_BANK_SFTP_PORT must be an integer, got {raw_port!r}"
            ) from exc
        inbound = _env("STANDARD_BANK_SFTP_INBOUND_DIR")
        return cls(
            sftp_host=_env("STANDARD_BANK_SFTP_HOST"),
            sftp_port=port,
            sftp_username=_env("STANDARD_BANK_SFTP_USERNAME"),
            host_key_sha256=_env("STANDARD_BANK_SFTP_HOST_KEY_SHA256"),
            inbound_dir=inbound,
            ack_dir=_env("STANDARD_BANK_SFTP_ACK_DIR") or inbound,
            account_identifier=_env("STANDARD_BANK_ACCOUNT_NUMBER"),
            account_name=_env("STANDARD_BANK_ACCOUNT_NAME"),
            password_present=bool(_env("STANDARD_BANK_SFTP_PASSWORD")),
            private_key_present=bool(_env("STANDARD_BANK_SFTP_PRIVATE_KEY")),
            enabled=_env("STANDARD_BANK_COLLECTION_ENABLED").lower()
            in {"1", "true", "yes", "on"},
        )

    def missing_fields(self) -> List[str]:
        """Names of absent mandatory settings. Never returns a value."""
        missing: List[str] = []
        if not self.sftp_host:
            missing.append("STANDARD_BANK_SFTP_HOST")
        if not self.sftp_username:
            missing.append("STANDARD_BANK_SFTP_USERNAME")
        if not (self.password_present or self.private_key_present):
            missing.append("STANDARD_BANK_SFTP_PRIVATE_KEY|STANDARD_BANK_SFTP_PASSWORD")
        if not self.host_key_sha256:
            missing.append("STANDARD_BANK_SFTP_HOST_KEY_SHA256")
        if not self.inbound_dir:
            missing.append("STANDARD_BANK_SFTP_INBOUND_DIR")
        if not self.account_identifier:
            missing.append("STANDARD_BANK_ACCOUNT_NUMBER")
        return missing

    def validate(self) -> None:
        """Fail closed on incomplete or implausible configuration."""
        missing = self.missing_fields()
        if missing:
            raise StandardBankConfigurationError(
                "Standard Bank collection configuration incomplete; missing: "
                + ", ".join(missing)
            )
        host = self.sftp_host.lower()
        if host.endswith(".korenet.cloud"):
            raise StandardBankConfigurationError(
                f"STANDARD_BANK_SFTP_HOST {self.sftp_host!r} is a KoreNet host, not a "
                "Standard Bank endpoint. Collecting from our own ingress would "
                "manufacture a bank rail that carries nothing."
            )
        try:
            normalise_pin(self.host_key_sha256)
        except Exception as exc:
            raise StandardBankConfigurationError(
                f"STANDARD_BANK_SFTP_HOST_KEY_SHA256 must be the {_SHA256_B64_RE_HINT}"
            ) from exc

    def redacted(self) -> Dict[str, Any]:
        """Diagnostics view carrying no credential material."""
        return {
            "bic": STANDARD_BANK_BIC,
            "sftpHost": self.sftp_host,
            "sftpPort": self.sftp_port,
            "sftpUsername": self.sftp_username,
            "hostKeyPinned": bool(self.host_key_sha256),
            "passwordPresent": self.password_present,
            "privateKeyPresent": self.private_key_present,
            "inboundDir": self.inbound_dir,
            "ackDir": self.ack_dir,
            "accountSuffix": (
                self.account_identifier[-4:] if self.account_identifier else ""
            ),
            "collectionEnabled": self.enabled,
        }


class StandardBankCollector:
    """Read-only inbound collector for the Standard Bank file channel."""

    def __init__(self, config: StandardBankCollectorConfig, sftp: SftpLike) -> None:
        self._config = config
        self._sftp = sftp

    @property
    def config(self) -> StandardBankCollectorConfig:
        return self._config

    def collect_statements(self) -> Tuple[CollectedFile, ...]:
        return self._collect(self._config.inbound_dir, STATEMENT_PATTERNS)

    def collect_status_reports(self) -> Tuple[CollectedFile, ...]:
        return self._collect(self._config.ack_dir, STATUS_PATTERNS)

    def _collect(
        self, directory: str, patterns: Sequence[str]
    ) -> Tuple[CollectedFile, ...]:
        if not directory:
            raise StandardBankConfigurationError(
                "inbound directory is not configured; refusing to guess a path "
                "on the bank server"
            )
        return collect_matching_files(self._sftp, directory, patterns)


def open_pinned_sftp(config: StandardBankCollectorConfig, *, timeout: int = 30):
    """Open a paramiko SFTP session to Standard Bank with the host key pinned."""
    try:
        import paramiko
    except ImportError as exc:
        raise CollectionError(
            "paramiko is required for Standard Bank statement collection"
        ) from exc

    config.validate()

    transport = paramiko.Transport((config.sftp_host, config.sftp_port))
    transport.start_client(timeout=timeout)
    verify_host_key(config.host_key_sha256, transport.get_remote_server_key().asbytes())

    private_key = os.environ.get("STANDARD_BANK_SFTP_PRIVATE_KEY", "")
    if private_key:
        import io

        passphrase = os.environ.get("STANDARD_BANK_SFTP_PRIVATE_KEY_PASSPHRASE") or None
        key = paramiko.RSAKey.from_private_key(io.StringIO(private_key), passphrase)
        transport.auth_publickey(config.sftp_username, key)
    else:
        transport.auth_password(
            config.sftp_username, os.environ.get("STANDARD_BANK_SFTP_PASSWORD", "")
        )

    if not transport.is_authenticated():
        raise CollectionError("Standard Bank SFTP authentication failed")
    return paramiko.SFTPClient.from_transport(transport), transport


__all__ = [
    "STANDARD_BANK_BIC",
    "STANDARD_BANK_NAME",
    "STANDARD_BANK_COUNTRY",
    "STANDARD_BANK_CURRENCY",
    "StandardBankCollectorConfig",
    "StandardBankCollector",
    "StandardBankConfigurationError",
    "open_pinned_sftp",
    "CollectedFile",
    "CollectionError",
    "HostKeyMismatch",
    "host_key_fingerprint",
    "select_files",
]

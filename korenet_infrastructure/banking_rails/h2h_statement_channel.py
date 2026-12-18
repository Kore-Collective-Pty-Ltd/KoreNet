"""
Bank-agnostic, read-only host-to-host statement channel.

Gives connectors that have no bank-specific statement API a standards-based
way to read statements: the bank publishes ISO 20022 ``camt.053`` or SWIFT
``MT940`` files to an SFTP inbound directory, and this channel collects and
parses them into a :class:`BankStatement`.

Configuration comes only from the environment (Key Vault CSI mount), using a
per-bank prefix, e.g. ``JPMORGAN_STATEMENT_SFTP_HOST``:

    {PREFIX}_STATEMENT_SFTP_HOST            host or sftp://user@host:port
    {PREFIX}_STATEMENT_SFTP_PORT            default 22
    {PREFIX}_STATEMENT_SFTP_USERNAME
    {PREFIX}_STATEMENT_SFTP_PASSWORD        or ..._SFTP_PRIVATE_KEY (+ _PASSPHRASE)
    {PREFIX}_STATEMENT_SFTP_HOST_KEY_SHA256 pinned host key (SHA256:...)
    {PREFIX}_STATEMENT_INBOUND_DIR
    {PREFIX}_STATEMENT_FORMAT               camt053 (default) | mt940
    {PREFIX}_STATEMENT_FILE_PATTERNS        comma-separated globs (optional)
    {PREFIX}_STATEMENT_CURRENCY             expected currency (optional)

Fail-closed:
  - Missing or placeholder configuration raises
    :class:`StatementRetrievalUnavailableError` (an explicit puller skip).
  - An unpinned or mismatched host key is refused.
  - No published file, or no statement for the requested account, raises
    :class:`NoInboundStatement` — never an empty statement.

Read-only: this channel lists and downloads files; it never uploads,
deletes, renames or initiates payments.
"""

from __future__ import annotations

import dataclasses
import io
import json
import logging
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

from .bank_ledger_ingestion import BankStatement
from .base import StatementRetrievalUnavailableError

logger = logging.getLogger("KoreNet.BankingRails.H2HStatement")

PLACEHOLDER_VALUES = frozenset({"", "REPLACE_ME", "PENDING", "CHANGEME", "TBD"})

DEFAULT_PATTERNS = {
    "camt053": ("*.xml", "*camt053*", "*camt.053*"),
    "mt940": ("*.sta", "*.mt940", "*.940", "*mt940*", "*.txt"),
}


class NoInboundStatement(NotImplementedError):
    """No statement was published. Distinct from a statement with no entries."""


class H2HStatementCollectionError(RuntimeError):
    """The statement channel is configured but collection failed."""


def _value(name: str) -> str:
    raw = (os.environ.get(name) or "").strip()
    return "" if raw.upper() in PLACEHOLDER_VALUES else raw


def _normalise_account(account: str) -> str:
    return "".join(str(account or "").split()).upper()


@dataclass(frozen=True)
class H2HStatementConfig:
    """Bank-issued SFTP statement parameters. Secrets are never stored here."""

    prefix: str
    host: str
    port: int
    username: str
    password_present: bool
    private_key_present: bool
    host_key_sha256: str
    inbound_dir: str
    statement_format: str
    patterns: Tuple[str, ...]
    currency: str

    def env(self, suffix: str) -> str:
        return f"{self.prefix}_STATEMENT_{suffix}"

    @classmethod
    def from_env(cls, prefix: str) -> "H2HStatementConfig":
        if not prefix:
            raise StatementRetrievalUnavailableError(
                "connector has no STATEMENT_ENV_PREFIX; no statement channel wired"
            )

        def name(suffix: str) -> str:
            return f"{prefix}_STATEMENT_{suffix}"

        target = _value(name("SFTP_HOST"))
        host, uri_port, uri_user = target, None, ""
        if "://" in target:
            parsed = urlparse(target)
            if parsed.scheme != "sftp":
                raise StatementRetrievalUnavailableError(
                    f"{name('SFTP_HOST')} scheme {parsed.scheme!r} is not sftp"
                )
            host, uri_port, uri_user = (
                parsed.hostname or "",
                parsed.port,
                parsed.username or "",
            )

        raw_port = _value(name("SFTP_PORT")) or str(uri_port or 22)
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise StatementRetrievalUnavailableError(
                f"{name('SFTP_PORT')} must be an integer"
            ) from exc

        statement_format = (_value(name("FORMAT")) or "camt053").lower()
        if statement_format not in DEFAULT_PATTERNS:
            raise StatementRetrievalUnavailableError(
                f"{name('FORMAT')} must be one of {sorted(DEFAULT_PATTERNS)}"
            )
        patterns = (
            tuple(
                p.strip() for p in _value(name("FILE_PATTERNS")).split(",") if p.strip()
            )
            or DEFAULT_PATTERNS[statement_format]
        )

        return cls(
            prefix=prefix,
            host=host,
            port=port,
            username=_value(name("SFTP_USERNAME")) or uri_user,
            password_present=bool(_value(name("SFTP_PASSWORD"))),
            private_key_present=bool(_value(name("SFTP_PRIVATE_KEY"))),
            host_key_sha256=_value(name("SFTP_HOST_KEY_SHA256")),
            inbound_dir=_value(name("INBOUND_DIR")),
            statement_format=statement_format,
            patterns=patterns,
            currency=_value(name("CURRENCY")).upper(),
        )

    def require(self) -> None:
        """Raise an explicit skip naming every missing setting (names only)."""
        missing: List[str] = []
        if not self.host:
            missing.append(self.env("SFTP_HOST"))
        if not self.username:
            missing.append(self.env("SFTP_USERNAME"))
        if not (self.password_present or self.private_key_present):
            missing.append(
                f"{self.env('SFTP_PASSWORD')}|{self.env('SFTP_PRIVATE_KEY')}"
            )
        if not self.host_key_sha256:
            missing.append(self.env("SFTP_HOST_KEY_SHA256"))
        if not self.inbound_dir:
            missing.append(self.env("INBOUND_DIR"))
        if missing:
            raise StatementRetrievalUnavailableError(
                f"{self.prefix} H2H statement channel not configured "
                f"(unset or placeholder): {', '.join(missing)}"
            )


def _load_private_key(paramiko: Any, pem: str, passphrase: Optional[str]) -> Any:
    errors = []
    for key_type in ("Ed25519Key", "ECDSAKey", "RSAKey"):
        key_cls = getattr(paramiko, key_type, None)
        if key_cls is None:
            continue
        try:
            return key_cls.from_private_key(io.StringIO(pem), passphrase)
        except Exception as exc:  # noqa: BLE001 - try the next key type
            errors.append(type(exc).__name__)
    raise H2HStatementCollectionError(
        f"SFTP private key could not be loaded ({', '.join(errors)})"
    )


def open_pinned_sftp(config: H2HStatementConfig, *, timeout: int = 30):
    """Open a paramiko SFTP session with the host key pinned. Returns (sftp, transport)."""
    try:
        import paramiko
    except ImportError as exc:
        raise H2HStatementCollectionError(
            "paramiko is required for H2H statement collection"
        ) from exc

    from .csob_sk_collector import verify_host_key

    config.require()
    transport = paramiko.Transport((config.host, config.port))
    try:
        transport.start_client(timeout=timeout)
        verify_host_key(
            config.host_key_sha256, transport.get_remote_server_key().asbytes()
        )
        pem = _value(config.env("SFTP_PRIVATE_KEY"))
        if pem:
            passphrase = _value(config.env("SFTP_PRIVATE_KEY_PASSPHRASE")) or None
            transport.auth_publickey(
                config.username, _load_private_key(paramiko, pem, passphrase)
            )
        else:
            transport.auth_password(
                config.username, _value(config.env("SFTP_PASSWORD"))
            )
        if not transport.is_authenticated():
            raise H2HStatementCollectionError("SFTP authentication failed")
        return paramiko.SFTPClient.from_transport(transport), transport
    except Exception:
        transport.close()
        raise


SftpOpener = Callable[[H2HStatementConfig], Tuple[Any, Any]]


def _camt053_statement_nodes(content: bytes) -> List[Any]:
    """Every ``BkToCstmrStmt/Stmt`` element; one file may carry several accounts."""
    from defusedxml import ElementTree as SafeET

    try:
        root = SafeET.fromstring(content)
    except Exception:  # noqa: BLE001 - parse_camt053 raises the real error
        return []
    local = lambda tag: tag.rsplit("}", 1)[-1]  # noqa: E731
    return [
        stmt
        for group in root
        if local(group.tag) == "BkToCstmrStmt"
        for stmt in group
        if local(stmt.tag) == "Stmt"
    ]


def _parse(content: bytes, config: H2HStatementConfig) -> List[BankStatement]:
    if config.statement_format == "mt940":
        from .mt940_parser import parse_mt940_statements

        return parse_mt940_statements(content)
    from xml.etree import ElementTree as ET

    from .csob_sk_camt053 import parse_camt053

    nodes = _camt053_statement_nodes(content)
    if len(nodes) <= 1:
        return [parse_camt053(content)]
    return [parse_camt053(ET.tostring(node)) for node in nodes]


def _newest_last(sftp: Any, files: Sequence[Any]) -> List[Any]:
    """Order by server modification time; names alone do not sort by date."""

    def mtime(collected: Any) -> float:
        try:
            value = getattr(sftp.stat(collected.remote_path), "st_mtime", None)
        except Exception as exc:
            raise H2HStatementCollectionError(
                f"cannot read modification time of {collected.remote_path!r}: "
                f"{type(exc).__name__}; refusing to guess which statement is newest"
            ) from exc
        if value is None:
            raise H2HStatementCollectionError(
                f"server reported no modification time for {collected.remote_path!r}; "
                "refusing to guess which statement is newest"
            )
        return float(value)

    return sorted(files, key=lambda f: (mtime(f), f.name))


def collect_statement(
    config: H2HStatementConfig,
    account: str,
    *,
    bank_label: str,
    opener: SftpOpener = open_pinned_sftp,
) -> BankStatement:
    """Collect the newest published statement for ``account``."""
    from .csob_sk_collector import collect_matching_files

    config.require()
    sftp, transport = opener(config)
    try:
        files = collect_matching_files(sftp, config.inbound_dir, config.patterns)
        files = _newest_last(sftp, files)
    finally:
        try:
            sftp.close()
        finally:
            transport.close()

    if not files:
        raise NoInboundStatement(
            f"{bank_label}: no {config.statement_format} statement present in "
            f"{config.inbound_dir!r}"
        )

    wanted = _normalise_account(account)
    for collected in reversed(files):
        for statement in reversed(_parse(collected.content, config)):
            if _normalise_account(statement.account) != wanted:
                continue
            if config.currency and statement.currency != config.currency:
                raise H2HStatementCollectionError(
                    f"{bank_label}: statement {statement.statement_id} currency "
                    f"{statement.currency} is not the expected {config.currency}"
                )
            # Provenance for the statement-store bridge (G-P0-007): the SFTP
            # file name + content hash + negotiated format are the evidence of
            # where this statement came from.
            statement = dataclasses.replace(
                statement,
                account=account,
                source_channel=f"h2h-statement:{config.prefix.lower()}",
                source_format=config.statement_format,
                source_file_name=collected.name,
                source_sha256=collected.sha256,
            )
            logger.info(
                json.dumps(
                    {
                        "eventType": "H2HStatementCollected",
                        "source": "banking-rails-h2h-statement",
                        "severity": "LOW",
                        "correlationId": os.environ.get("KORENET_CORRELATION_ID")
                        or str(uuid.uuid4()),
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "context": {
                            "bank": bank_label,
                            "file": collected.name,
                            "sha256": collected.sha256,
                            "statementId": statement.statement_id,
                            "entryCount": len(statement.entries),
                            "balanced": statement.is_balanced(),
                        },
                    }
                )
            )
            return statement

    raise NoInboundStatement(
        f"{bank_label}: {len(files)} statement file(s) collected but none for "
        "the requested account"
    )


class H2HStatementMixin:
    """
    Adds read-only H2H statement retrieval to a connector.

    Place before the connector base class so it overrides the base
    ``fetch_statement``. Subclasses set ``STATEMENT_ENV_PREFIX``.
    """

    STATEMENT_ENV_PREFIX: str = ""
    _statement_sftp_opener: Optional[SftpOpener] = None

    def fetch_statement(
        self,
        account: str,
        *,
        since: Optional[str] = None,
        until: Optional[str] = None,
    ) -> BankStatement:
        """Collect the newest statement file; ``since``/``until`` are not applied,
        because a bank statement is only provable as a whole (opening + entries
        = closing)."""
        config = H2HStatementConfig.from_env(self.STATEMENT_ENV_PREFIX)
        label = (
            f"{getattr(self, '_bank_name', type(self).__name__)} "
            f"({getattr(self, '_bic', '?')})"
        )
        return collect_statement(
            config,
            account,
            bank_label=label,
            opener=self._statement_sftp_opener or open_pinned_sftp,
        )


__all__: Sequence[str] = (
    "H2HStatementConfig",
    "H2HStatementMixin",
    "H2HStatementCollectionError",
    "NoInboundStatement",
    "collect_statement",
    "open_pinned_sftp",
)

"""Edge-gateway configuration — every bank-facing value is env/Key Vault sourced.

No bank host, credential, directory or account is defaulted in code. A bank
edge that lacks bank-issued configuration runs as a corridor proxy only and
reports ``collectionConfigured=false``; it never guesses an endpoint.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_TRUE = {"1", "true", "yes", "on"}


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class EdgeConfigError(RuntimeError):
    """Configuration is internally inconsistent or claims a KoreNet host."""


@dataclass(frozen=True)
class SftpCollectorConfig:
    """Per-bank SFTP pull channel, driven by ``<BANK_KEY>_*`` env vars."""

    bank_key: str
    host: str
    port: int
    username: str
    host_key_sha256: str
    inbound_dir: str
    ack_dir: str
    account_identifier: str
    password_present: bool
    private_key_present: bool
    enabled: bool

    def missing_fields(self) -> List[str]:
        prefix = f"{self.bank_key}_"
        missing: List[str] = []
        if not self.host:
            missing.append(f"{prefix}SFTP_HOST")
        if not self.username:
            missing.append(f"{prefix}SFTP_USERNAME")
        if not (self.password_present or self.private_key_present):
            missing.append(
                f"{prefix}SFTP_PRIVATE_KEY|{prefix}SFTP_PASSWORD"
            )
        if not self.host_key_sha256:
            missing.append(f"{prefix}SFTP_HOST_KEY_SHA256")
        if not self.inbound_dir:
            missing.append(f"{prefix}SFTP_INBOUND_DIR")
        if not self.account_identifier:
            missing.append(f"{prefix}ACCOUNT_NUMBER")
        return missing

    @property
    def configured(self) -> bool:
        return not self.missing_fields()

    def redacted(self) -> Dict[str, Any]:
        return {
            "sftpHost": self.host,
            "sftpPort": self.port,
            "sftpUsername": self.username,
            "hostKeyPinned": bool(self.host_key_sha256),
            "passwordPresent": self.password_present,
            "privateKeyPresent": self.private_key_present,
            "inboundDir": self.inbound_dir,
            "ackDir": self.ack_dir,
            "accountSuffix": (
                self.account_identifier[-4:] if self.account_identifier else ""
            ),
        }


@dataclass(frozen=True)
class EdgeConfig:
    edge_node_id: str
    region: str
    bank_slug: str
    bank_key: str
    bank_bic: str
    bank_name: str
    upstream_url: str
    upstream_ca_bundle: Optional[str]
    proxy_verify_tls: bool
    proxy_timeout_seconds: int
    ingestor_url: str
    webhook_secret_present: bool
    poll_seconds: int
    sftp: SftpCollectorConfig

    @property
    def collection_enabled(self) -> bool:
        return self.sftp.enabled

    @property
    def collection_configured(self) -> bool:
        return self.sftp.configured

    def unmet_requirements(self) -> List[str]:
        reqs: List[str] = []
        if not self.upstream_url:
            reqs.append("KORENET_EDGE_UPSTREAM")
        if self.collection_enabled:
            reqs.extend(self.sftp.missing_fields())
            if not self.webhook_secret_present:
                reqs.append("ICI_WEBHOOK_SECRET")
        return reqs


def _sftp_config(bank_key: str) -> SftpCollectorConfig:
    p = f"{bank_key}_"
    raw_port = _env(f"{p}SFTP_PORT") or "22"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise EdgeConfigError(
            f"{p}SFTP_PORT must be an integer, got {raw_port!r}"
        ) from exc
    inbound = _env(f"{p}SFTP_INBOUND_DIR")
    return SftpCollectorConfig(
        bank_key=bank_key,
        host=_env(f"{p}SFTP_HOST"),
        port=port,
        username=_env(f"{p}SFTP_USERNAME"),
        host_key_sha256=_env(f"{p}SFTP_HOST_KEY_SHA256"),
        inbound_dir=inbound,
        ack_dir=_env(f"{p}SFTP_ACK_DIR") or inbound,
        account_identifier=_env(f"{p}ACCOUNT_NUMBER"),
        password_present=bool(_env(f"{p}SFTP_PASSWORD")),
        private_key_present=bool(_env(f"{p}SFTP_PRIVATE_KEY")),
        enabled=_env(f"{p}COLLECTION_ENABLED").lower() in _TRUE,
    )


def load_config() -> EdgeConfig:
    bank_key = _env("KORENET_BANK_KEY").upper().replace("-", "_")
    upstream = _env("KORENET_EDGE_UPSTREAM").rstrip("/")
    poll = _env("EDGE_POLL_SECONDS") or "300"
    try:
        poll_seconds = max(30, int(poll))
    except ValueError as exc:
        raise EdgeConfigError(
            f"EDGE_POLL_SECONDS must be an integer, got {poll!r}"
        ) from exc

    cfg = EdgeConfig(
        edge_node_id=_env("KORENET_EDGE_NODE_ID", "edge-unknown"),
        region=_env("KORENET_EDGE_REGION", "unknown"),
        bank_slug=_env("KORENET_BANK_SLUG", "unknown"),
        bank_key=bank_key or "UNKNOWN",
        bank_bic=_env("KORENET_BANK_BIC", ""),
        bank_name=_env("KORENET_BANK_NAME", ""),
        upstream_url=upstream,
        upstream_ca_bundle=_env("KORENET_EDGE_UPSTREAM_CA_BUNDLE") or None,
        proxy_verify_tls=_env("KORENET_EDGE_PROXY_VERIFY_TLS", "true").lower()
        in _TRUE,
        proxy_timeout_seconds=int(_env("KORENET_EDGE_PROXY_TIMEOUT", "15")),
        ingestor_url=_env(
            "ICI_WEBHOOK_URL",
            "http://inward-confirmation-ingestor.default.svc.cluster.local",
        ).rstrip("/"),
        webhook_secret_present=bool(_env("ICI_WEBHOOK_SECRET")),
        poll_seconds=poll_seconds,
        sftp=_sftp_config(bank_key) if bank_key else _sftp_config("BANK"),
    )

    # A "bank endpoint" that resolves to our own ingress manufactures evidence.
    host = cfg.sftp.host.lower()
    if host and host.endswith(".korenet.cloud"):
        raise EdgeConfigError(
            f"{cfg.bank_key}_SFTP_HOST {cfg.sftp.host!r} is a KoreNet host, not "
            "a bank endpoint. Refusing to run a rail that collects from ourselves."
        )
    return cfg

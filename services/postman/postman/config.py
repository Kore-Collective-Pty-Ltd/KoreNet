"""Postman configuration — environment-driven, fail-closed.

A postbox vault is resolved per beneficiary BIC from NOMFC_VAULT_PATTERN
(default ``kv-nomfc-{bic}``). The pattern is rendered against the lowercased
BIC with hyphens preserved, matching the kv-edge-* convention.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class PostmanConfig:
    vault_pattern: str = "kv-nomfc-{bic}"
    vault_name_override: str = ""          # NOMFC_VAULT_NAME — force a single vault
    azure_subscription: str = ""
    universal_settlement_url: str = (
        "http://universal-settlement.korenet.svc.cluster.local"
    )
    rtn_callback_enabled: bool = True
    rtn_evidence_path: str = "/api/settlement/callback/rtn"
    # Emits RTN_EARLY_ACK when a delivered envelope carries an accepted-for-
    # settlement status — forwards the bank's acceptance signal to the
    # escrow-release path; postbox delivery alone never produces one.
    rtn_early_ack_enabled: bool = True
    service_bus_connection: str = ""
    service_bus_topic: str = "postman-events"
    mssql_connection: str = ""             # optional pull-mode claim source
    poll_seconds: int = 30
    postbox_bics: tuple = ()               # BICs this instance serves (empty = all)
    correlation_source: str = "postman"
    environment: str = "Production"


def _bic_to_vault_fragment(bic: str) -> str:
    return "".join(ch for ch in bic.strip().lower() if ch.isalnum() or ch == "-")


_ODBC_DRIVER = "ODBC Driver 18 for SQL Server"

# ADO.NET keys that map onto msodbcsql18 equivalents
_ADO_KEY_MAP = {
    "server": "SERVER", "data source": "SERVER", "address": "SERVER",
    "addr": "SERVER", "network address": "SERVER",
    "database": "DATABASE", "initial catalog": "DATABASE",
    "user id": "UID", "uid": "UID", "user": "UID",
    "password": "PWD", "pwd": "PWD",
}

# ADO-only keys with no ODBC equivalent — dropped, not passed through
_ADO_DROP_KEYS = {
    "persist security info", "pooling", "multipleactiveresultsets",
    "max pool size", "min pool size", "application name", "app",
    "applicationintent", "application intent", "workstation id",
    "packet size", "connectretrycount", "connect retry count",
    "connectretryinterval", "connect retry interval",
    "column encryption setting", "command timeout",
}


def _normalize_odbc_connection(conn: str) -> str:
    """Translate an ADO.NET-style SQL connection string into a form
    pyodbc/msodbcsql18 accepts. Strings already carrying a DRIVER= token
    pass through unchanged."""
    if not conn:
        return ""
    if "driver=" in conn.lower():
        return conn
    parts = []
    for seg in conn.split(";"):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        kl, v = k.strip().lower(), v.strip()
        if kl in _ADO_DROP_KEYS:
            continue
        if kl in ("encrypt", "encryption"):
            parts.append(
                f"Encrypt={'yes' if v.lower() in ('true', 'yes', 'mandatory', 'strict') else 'no'}")
        elif kl in ("trustservercertificate", "trust server certificate"):
            parts.append(
                f"TrustServerCertificate={'yes' if v.lower() in ('true', 'yes') else 'no'}")
        elif kl in ("integrated security", "trusted_connection"):
            if v.lower() in ("true", "yes", "sspi"):
                parts.append("Trusted_Connection=yes")
        elif kl in ("connect timeout", "connection timeout", "timeout"):
            parts.append(f"Connection Timeout={v}")
        elif kl in _ADO_KEY_MAP:
            parts.append(f"{_ADO_KEY_MAP[kl]}={v}")
        elif kl == "authentication":
            # ADO writes e.g. "Active Directory Service Principal"; msodbcsql18
            # wants the same token with the spaces stripped.
            parts.append(f"Authentication={v.replace(' ', '')}")
        else:
            parts.append(f"{k.strip()}={v}")
    return f"DRIVER={{{_ODBC_DRIVER}}};" + ";".join(parts)


def load_config() -> PostmanConfig:
    bics = tuple(
        b.strip().upper()
        for b in os.environ.get("POSTBOX_BICS", "").split(",")
        if b.strip()
    )
    return PostmanConfig(
        vault_pattern=os.environ.get("NOMFC_VAULT_PATTERN", "kv-nomfc-{bic}"),
        vault_name_override=os.environ.get("NOMFC_VAULT_NAME", ""),
        azure_subscription=os.environ.get("AZURE_SUBSCRIPTION_ID", ""),
        universal_settlement_url=os.environ.get(
            "UNIVERSAL_SETTLEMENT_URL",
            "http://universal-settlement.korenet.svc.cluster.local",
        ),
        rtn_callback_enabled=os.environ.get("RTN_CALLBACK_ENABLED", "true").lower()
        == "true",
        rtn_evidence_path=os.environ.get(
            "RTN_EVIDENCE_PATH", "/api/settlement/callback/rtn"
        ),
        rtn_early_ack_enabled=os.environ.get(
            "RTN_EARLY_ACK_ENABLED", "true").lower() == "true",
        service_bus_connection=os.environ.get(
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            os.environ.get("SERVICEBUS_CONNECTION_STRING", ""),
        ),
        service_bus_topic=os.environ.get("POSTMAN_TOPIC", "postman-events"),
        mssql_connection=_normalize_odbc_connection(
            os.environ.get("MSSQL_CONNECTION_STRING", "")),
        poll_seconds=int(os.environ.get("POSTMAN_POLL_SECONDS", "30")),
        postbox_bics=bics,
        environment=os.environ.get("ASPNETCORE_ENVIRONMENT", "Production"),
    )


def vault_name_for(cfg: PostmanConfig, bic: str) -> str:
    if cfg.vault_name_override:
        return cfg.vault_name_override
    return cfg.vault_pattern.replace("{bic}", _bic_to_vault_fragment(bic))

"""Golden Age System (G.A.S.) configuration — env-driven, fail-closed.

No credentials or connection strings are hardcoded. When a dependency is
unconfigured the service reports it honestly in readiness/capability output;
it never synthesizes a substitute.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GasConfig:
    # MSSQL / Azure SQL. Empty = volatile store (explicitly non-durable).
    sql_connection_string: str = ""
    sql_pool_size: int = 4

    # Service Bus fan-out. Empty = outbox rows accumulate, publish reported
    # as NOT_CONFIGURED (never silently dropped, never faked).
    service_bus_fqdn: str = ""
    events_topic: str = "korenet-gas-events"
    errors_topic: str = "korenet-infrastructure-errors"
    outbox_dispatch_seconds: int = 15

    # LICK signing keys (HMAC-SHA256). Empty = verification fails closed.
    receipt_lick_key: str = ""           # env GAS_RECEIPT_LICK_KEY
    signing_lick_key: str = ""           # env GAS_SIGNING_LICK_KEY (certificates)

    # Evidence freshness bound for chain evaluation.
    max_receipt_age_seconds: int = 86_400

    # Fleet auth posture.
    auth_enforce: bool = False
    jwt_issuer: str = "https://auth.korenet.cloud"
    jwt_audience: str = "korenet-fleet"
    jwt_public_key: str = ""

    # Genesis evidence probing.
    korechain_rpc_url: str = ""
    korechain_anchor_block: int = 7
    evidence_dir: str = ""

    environment: str = "development"

    @staticmethod
    def from_env(env: dict | None = None) -> "GasConfig":
        src = env if env is not None else os.environ

        def get(name: str, default: str = "") -> str:
            return (src.get(name) or default).strip()

        def get_int(name: str, default: int) -> int:
            raw = get(name)
            if not raw:
                return default
            try:
                return int(raw)
            except ValueError:
                return default

        return GasConfig(
            sql_connection_string=get("GAS_SQL_CONNECTION_STRING"),
            sql_pool_size=max(1, get_int("GAS_SQL_POOL_SIZE", 4)),
            service_bus_fqdn=get("SERVICE_BUS_NAMESPACE_FQDN"),
            events_topic=get("GAS_EVENTS_TOPIC", "korenet-gas-events"),
            errors_topic=get("GAS_ERRORS_TOPIC", "korenet-infrastructure-errors"),
            outbox_dispatch_seconds=max(5, get_int("GAS_OUTBOX_DISPATCH_SECONDS", 15)),
            receipt_lick_key=get("GAS_RECEIPT_LICK_KEY") or get("LICK_HMAC_KEY"),
            signing_lick_key=get("GAS_SIGNING_LICK_KEY") or get("LICK_HMAC_KEY"),
            max_receipt_age_seconds=max(60, get_int("GAS_MAX_RECEIPT_AGE_SECONDS", 86_400)),
            auth_enforce=get("GAS_AUTH_ENFORCE", "false").lower() == "true",
            jwt_issuer=get("GAS_JWT_ISSUER", "https://auth.korenet.cloud"),
            jwt_audience=get("GAS_JWT_AUDIENCE", "korenet-fleet"),
            jwt_public_key=get("GAS_JWT_PUBLIC_KEY"),
            korechain_rpc_url=get("KORECHAIN_RPC_URL"),
            korechain_anchor_block=get_int("KORECHAIN_ANCHOR_BLOCK", 7),
            evidence_dir=get("KORENET_SOVEREIGN_EVIDENCE_DIR"),
            environment=get("GAS_ENVIRONMENT", "development"),
        )

    def surface(self) -> dict:
        """Honest configuration surface — booleans, never values."""
        return {
            "sqlConfigured": bool(self.sql_connection_string),
            "serviceBusConfigured": bool(self.service_bus_fqdn),
            "receiptSigningKeyProvisioned": bool(self.receipt_lick_key),
            "certificateSigningKeyProvisioned": bool(self.signing_lick_key),
            "authEnforced": self.auth_enforce,
            "jwtKeyProvisioned": bool(self.jwt_public_key),
            "korechainRpcConfigured": bool(self.korechain_rpc_url),
            "environment": self.environment,
        }

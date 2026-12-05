"""Environment-driven configuration for the Payment Confirmation Reconciler.

All values are read from the environment (Key Vault / Workload Identity in-cluster).
No secrets are ever hardcoded. The service defaults to OBSERVE mode: it classifies
and reports but never transmits an outbound bank message. ACTIVE mode additionally
(re)transmits confirmations, and requires a live SWIFT gateway to be configured.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _get_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, str(default)).strip())
    except (TypeError, ValueError):
        return default


def _get_float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, str(default)).strip())
    except (TypeError, ValueError):
        return default


# "ABOR" anywhere in a BIC is the signature of the fabricated-BIC family that litters
# old evidence packs - MABORBEAXXX (fake Euroclear; genuine MGTCBEBEECL), FIABORJX
# (fake FNB; genuine FIRNZAJJ), CABORJJ, BABORJX, IMABORWK and ~70 more. No genuine
# counterparty BIC in this estate contains it, so substring is the correct test; a
# prefix test would miss FIABORJX, which sat in the authoritative bank_profile table.
BANNED_BIC_MARKERS = ("ABOR",)


def is_banned_bic(bic: Optional[str]) -> bool:
    normalised = (bic or "").strip().upper()
    return any(marker in normalised for marker in BANNED_BIC_MARKERS)


# Reconcile modes. OBSERVE never transmits; ACTIVE may (re)transmit via the gateway.
MODE_OBSERVE = "observe"
MODE_ACTIVE = "active"


@dataclass(frozen=True)
class Settings:
    """Immutable settings snapshot."""

    # ---- service ---------------------------------------------------------
    health_port: int = field(default_factory=lambda: _get_int("HEALTH_PORT", 8080))
    mode: str = field(
        default_factory=lambda: (os.getenv("PCR_MODE", MODE_OBSERVE) or MODE_OBSERVE)
        .strip()
        .lower()
    )

    # ---- reconciliation loop --------------------------------------------
    loop_enabled: bool = field(
        default_factory=lambda: _get_bool("PCR_LOOP_ENABLED", False)
    )
    loop_interval_s: int = field(
        default_factory=lambda: _get_int("PCR_LOOP_INTERVAL_S", 300)
    )
    # Payments older than this without a confirmation are ESCALATED as likely-dropped.
    escalate_after_minutes: int = field(
        default_factory=lambda: _get_int("PCR_ESCALATE_AFTER_MINUTES", 30)
    )
    # Only payments DISPATCHED within this recent window are scanned for escalation.
    # This keeps the loop actionable (recent likely-dropped payments) and prevents a
    # flood of repeat escalations for stale historical rows on every cycle. Default 48h.
    pending_window_minutes: int = field(
        default_factory=lambda: _get_int("PCR_PENDING_WINDOW_MINUTES", 2880)
    )
    # Hard defence-in-depth cap on the number of escalation events emitted per cycle,
    # so a mis-sized window can never flood the settlement error bus. Default 50.
    escalate_max_per_cycle: int = field(
        default_factory=lambda: _get_int("PCR_ESCALATE_MAX_PER_CYCLE", 50)
    )
    max_batch: int = field(default_factory=lambda: _get_int("PCR_MAX_BATCH", 500))

    # ---- SWIFT gateway (outbound transmit; fail-closed) -----------------
    swift_gateway_url: str = field(
        default_factory=lambda: (os.getenv("SWIFT_GATEWAY_URL") or "").strip()
    )
    swift_gateway_timeout_s: float = field(
        default_factory=lambda: _get_float("SWIFT_GATEWAY_TIMEOUT_S", 20.0)
    )
    sender_bic: str = field(
        default_factory=lambda: (os.getenv("KORE_SENDER_BIC") or "").strip()
    )

    # ---- outbound ACK / status-request message format ------------------
    # When chasing a missing confirmation the reconciler nudges the receiver bank.
    # FIN corridors use an MT199 REQUEST_ACKNOWLEDGMENT; ISO 20022 MX corridors
    # (SEPA, TARGET2/T2, CBPR+) use a pacs.028 FIToFIPaymentStatusRequest instead.
    # Both are NON-VALUE-BEARING (no amount, never move funds). Values:
    #   "mt199"   (default) — always MT199 (backwards-compatible)
    #   "pacs028"           — always pacs.028
    #   "auto"              — pacs.028 for receivers whose BIC matches an MX prefix
    #                         (PCR_MX_RECEIVER_BICS), MT199 for everyone else.
    ack_message_format: str = field(
        default_factory=lambda: (
            os.getenv("PCR_ACK_MESSAGE_FORMAT", "mt199") or "mt199"
        )
        .strip()
        .lower()
    )
    # Comma-separated BIC prefixes routed via pacs.028 when ack_message_format="auto".
    mx_receiver_bics: str = field(
        default_factory=lambda: (os.getenv("PCR_MX_RECEIVER_BICS") or "").strip()
    )
    # ISO 20022 message identifier for the status request (CBPR+ default).
    pacs028_message_type: str = field(
        default_factory=lambda: (
            os.getenv("PCR_PACS028_MESSAGE_TYPE", "pacs.028.001.03")
            or "pacs.028.001.03"
        ).strip()
    )

    # ---- read-only backends for request types (fail-closed) -------------
    # A bank may request the credit line backing a transaction or its M1 tokens.
    # These are READ-ONLY status lookups against the real backends. This service
    # NEVER activates a credit line and NEVER mints/deploys M1 tokens — those are
    # financial-execution actions gated behind runbooks + the confirmation phrase
    # and are deliberately out of scope here. When a URL is unset the corresponding
    # request type fails closed (503) rather than fabricating a record.
    credit_line_status_url: str = field(
        default_factory=lambda: (os.getenv("CREDIT_LINE_STATUS_URL") or "").strip()
    )
    m1_token_status_url: str = field(
        default_factory=lambda: (os.getenv("M1_TOKEN_STATUS_URL") or "").strip()
    )
    # Read-only sources for pending payments and captured ACK evidence. When set, the
    # reconciler queries these in-cluster endpoints (GET). When unset, it falls back to
    # the in-repo GBCC aggregation for local/dev, and otherwise reports empty
    # (fail-closed) rather than inventing pending items or evidence.
    pending_source_url: str = field(
        default_factory=lambda: (os.getenv("PENDING_SOURCE_URL") or "").strip()
    )
    evidence_source_url: str = field(
        default_factory=lambda: (os.getenv("EVIDENCE_SOURCE_URL") or "").strip()
    )
    # Read-only SQL Server connection to the authoritative settlement tables. When
    # set (and no HTTP source URL overrides it), the reconciler reads pending
    # payments and bank-confirmation evidence directly from the database. Sourced
    # from Key Vault; never hardcoded. When unset, the DB path is simply skipped.
    pg_connection_string: str = field(
        default_factory=lambda: (
            os.getenv("KORENET_SQL_CONNECTION_STRING_ODBC")
            or os.getenv("SQL_CONNECTION_STRING")
            or os.getenv("KORENET_SQL_CONNECTION_STRING")
            or ""
        ).strip()
    )
    backend_timeout_s: float = field(
        default_factory=lambda: _get_float("PCR_BACKEND_TIMEOUT_S", 15.0)
    )

    # ---- inbound confirmation-request webhook ---------------------------
    # Shared HMAC secret banks sign their request body with (X-Kore-Signature).
    # Sourced from Key Vault. When unset, the webhook fails closed (401) — it never
    # serves confirmation data to an unauthenticated caller.
    webhook_secret: Optional[str] = field(
        default_factory=lambda: (os.getenv("PCR_WEBHOOK_SECRET") or "").strip() or None
    )
    webhook_auth_enforce: bool = field(
        default_factory=lambda: _get_bool("PCR_WEBHOOK_AUTH_ENFORCE", True)
    )

    # ---- Service Bus (inbound requests + outbound events) ---------------
    service_bus_fqdn: Optional[str] = field(
        default_factory=lambda: (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip()
        or None
    )
    service_bus_connection_string: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("SERVICEBUS_CONNECTION_STRING")
            or os.getenv("SERVICE_BUS_CONNECTION_STRING")
            or os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
            or ""
        ).strip()
        or None
    )
    # The inbound Service Bus consumer only starts when explicitly enabled AND a
    # namespace is configured — so a first deploy is safe (webhook still works) until
    # the request topic/subscription is provisioned.
    consumer_enabled: bool = field(
        default_factory=lambda: _get_bool("PCR_CONSUMER_ENABLED", False)
    )
    request_topic: str = field(
        default_factory=lambda: os.getenv(
            "PCR_REQUEST_TOPIC", "korenet-confirmation-requests"
        )
    )
    request_subscription: str = field(
        default_factory=lambda: os.getenv(
            "PCR_REQUEST_SUBSCRIPTION", "pcr-confirmation-consumer"
        )
    )
    # Consumer-side idempotency. Service Bus delivers at-least-once, so a message
    # can be redelivered (lock expiry, abandon, or broker/sender duplicate). When
    # enabled, the consumer skips a message it has already settled to completion,
    # keyed on the Service Bus message id, using a bounded per-replica LRU cache.
    dedup_enabled: bool = field(
        default_factory=lambda: _get_bool("PCR_DEDUP_ENABLED", True)
    )
    dedup_cache_size: int = field(
        default_factory=lambda: _get_int("PCR_DEDUP_CACHE_SIZE", 10000)
    )
    # Durable redelivery dedupe. Default is a JSONL store backed by
    # payment_truth.JsonlDedupeStore (vendored into the image) so settled
    # message ids survive restart and are shared across replicas on the same
    # filesystem. Path: PCR_DEDUPE_PATH, else <PCR_DATA_DIR>/dedupe.jsonl.
    # Opt out with PCR_DEDUP_STORE=memory (bounded per-replica LRU again).
    dedup_store: str = field(
        default_factory=lambda: (
            os.getenv("PCR_DEDUP_STORE", "jsonl") or "jsonl"
        ).strip().lower()
    )
    dedup_path: str = field(
        default_factory=lambda: (
            os.getenv("PCR_DEDUPE_PATH")
            or os.path.join(
                os.getenv("PCR_DATA_DIR", "/var/lib/pcr"), "dedupe.jsonl"
            )
        ).strip()
    )
    response_topic: str = field(
        default_factory=lambda: os.getenv(
            "PCR_RESPONSE_TOPIC", "korenet-confirmation-responses"
        )
    )
    error_topic: str = field(
        default_factory=lambda: os.getenv("PCR_ERROR_TOPIC", "korenet-payment-errors")
    )
    settlement_error_topic: str = field(
        default_factory=lambda: os.getenv(
            "PCR_SETTLEMENT_ERROR_TOPIC", "korenet-settlement-errors"
        )
    )

    # ---- operational alerting ------------------------------------------
    # Teams Workflows webhook sourced from Key Vault. Every PCR error attempts an
    # operational alert; missing/unreachable configuration is itself audit-logged.
    teams_webhook_url: str = field(
        default_factory=lambda: (os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
    )
    teams_timeout_s: float = field(
        default_factory=lambda: _get_float("PCR_TEAMS_TIMEOUT_S", 8.0)
    )

    # ---- LICK anchoring --------------------------------------------------
    lick_key: Optional[str] = field(
        default_factory=lambda: (os.getenv("PCR_LICK_KEY") or "").strip() or None
    )
    lick_allow_dev_key: bool = field(
        default_factory=lambda: _get_bool("PCR_LICK_ALLOW_DEV_KEY", False)
    )

    @property
    def is_active(self) -> bool:
        return self.mode == MODE_ACTIVE

    @property
    def transmit_configured(self) -> bool:
        # Readiness only needs the gateway. A sender BIC is NOT invented here: PCR's
        # source carries only the beneficiary, so transmit fails closed at send time
        # unless a real KORE_SENDER_BIC is supplied.
        return bool(self.swift_gateway_url)

    @property
    def sender_bic_is_banned(self) -> bool:
        return is_banned_bic(self.sender_bic)

    def ack_format_for(self, receiver_bic: Optional[str]) -> str:
        """Which outbound nudge format to use for a given receiver BIC.

        Returns "pacs028" or "mt199". In "auto" mode a receiver whose BIC starts
        with any configured MX prefix (``mx_receiver_bics``) is nudged via
        pacs.028; everyone else via MT199. Explicit modes always return that
        format. Any unrecognised value falls back to the safe MT199 default.
        """
        fmt = self.ack_message_format
        if fmt == "pacs028":
            return "pacs028"
        if fmt == "auto":
            bic = (receiver_bic or "").upper()
            prefixes = [
                p.strip().upper() for p in self.mx_receiver_bics.split(",") if p.strip()
            ]
            if bic and any(bic.startswith(p) for p in prefixes):
                return "pacs028"
            return "mt199"
        return "mt199"


def load_settings() -> Settings:
    return Settings()

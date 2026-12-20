"""Bank-agent-node configuration.

A bank node needs no bank credentials: instructions arrive via Service Bus /
universal-settlement push; evidence leaves signed to the ingestor. The only
secret is ICI_WEBHOOK_SECRET (shared ingestor HMAC).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class NodeConfig:
    bank_key: str
    bank_slug: str
    bank_bic: str
    bank_name: str
    node_id: str
    ingestor_url: str
    webhook_secret_present: bool
    sb_connection_present: bool
    sb_topic: str
    sb_subscription: str
    universal_settlement_url: str
    rtn_evidence_path: str = "/api/settlement/callback/rtn"
    rtn_registration_path: str = "/api/settlement/callback/rtn/transfers"
    rtn_callback_enabled: bool = True
    rtn_early_ack_enabled: bool = True

    def unmet_requirements(self) -> List[str]:
        reqs: List[str] = []
        if not self.bank_key or self.bank_key == "UNKNOWN":
            reqs.append("KORENET_BANK_KEY")
        if not self.webhook_secret_present:
            reqs.append("ICI_WEBHOOK_SECRET")
        if not self.sb_connection_present:
            # Instructions may still be pushed via HTTP from
            # universal-settlement — SB absence is a degraded capability,
            # reported not hidden.
            reqs.append("EDGE_INSTRUCTION_BUS_URL(serviceBusConnection)")
        if not self.rtn_evidence_path.startswith("/"):
            # A mangled path (e.g. MSYS-converted "C:/Program Files/...") must
            # never be POSTed to — the callback is disabled at load time and
            # the misconfiguration is surfaced, not hidden.
            reqs.append("RTN_EVIDENCE_PATH(invalid)")
        return reqs


def load_config() -> NodeConfig:
    bank_key = _env("KORENET_BANK_KEY").upper().replace("-", "_")
    rtn_evidence_path = _env("RTN_EVIDENCE_PATH", "/api/settlement/callback/rtn")
    rtn_path_valid = rtn_evidence_path.startswith("/")
    if not rtn_path_valid:
        import logging

        logging.getLogger("bank-agent.config").error(
            "RTN_EVIDENCE_PATH %r is not an absolute URL path — "
            "RTN callback disabled until corrected",
            rtn_evidence_path,
        )
    return NodeConfig(
        bank_key=bank_key or "UNKNOWN",
        bank_slug=_env("KORENET_BANK_SLUG", "unknown"),
        bank_bic=_env("KORENET_BANK_BIC", ""),
        bank_name=_env("KORENET_BANK_NAME", ""),
        node_id=_env("KORENET_EDGE_NODE_ID") or f"agent-{bank_key.lower()}",
        ingestor_url=_env(
            "ICI_WEBHOOK_URL",
            "http://inward-confirmation-ingestor.default.svc.cluster.local",
        ).rstrip("/"),
        webhook_secret_present=bool(_env("ICI_WEBHOOK_SECRET")),
        sb_connection_present=bool(_env("EDGE_INSTRUCTION_BUS_URL")),
        sb_topic=_env("BANK_SERVICE_BUS_TOPIC", "rail-events"),
        sb_subscription=_env(
            "BANK_SERVICE_BUS_SUBSCRIPTION",
            f"{_env('KORENET_BANK_SLUG','unknown')}-ledger-sync",
        ),
        universal_settlement_url=_env(
            "UNIVERSAL_SETTLEMENT_URL",
            "http://universal-settlement.korenet.svc.cluster.local",
        ).rstrip("/"),
        rtn_evidence_path=rtn_evidence_path,
        rtn_registration_path=_env(
            "RTN_REGISTRATION_PATH",
            rtn_evidence_path.rstrip("/") + "/transfers",
        ),
        rtn_callback_enabled=(
            _env("RTN_CALLBACK_ENABLED", "true").lower() in ("1", "true", "yes")
            and rtn_path_valid
        ),
        rtn_early_ack_enabled=_env("RTN_EARLY_ACK_ENABLED", "true").lower()
        in ("1", "true", "yes"),
    )

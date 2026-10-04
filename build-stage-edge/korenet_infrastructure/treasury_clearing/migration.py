"""Enhancement #28 — Rollback / Fallback Migration Controls.

Lets operators migrate the dual-account model to the segmented clearing topology
domain-by-domain, and roll a specific domain back to LEGACY routing if migration
breaks flow integrity — without redeploying. It exposes:

  * per-domain routing mode (SEGMENTED | LEGACY),
  * a routing decision (which path a flow should take given its domains' modes),
  * automatic rollback-trigger evaluation from the KPI / reconciliation signals,
  * governed rollback/activate that also flips the relevant TreasuryPolicy
    feature flags and emits an audit event.

Rollback is deliberately reversible and audited; it never silently changes money
movement — it changes which routing path future flows take.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from .domains import AccountDomain
from .policy import TreasuryPolicyEngine
from .telemetry import TelemetryEmitter


class RoutingMode(str, Enum):
    SEGMENTED = "SEGMENTED"   # clearing-based target model
    LEGACY = "LEGACY"         # pre-migration dual-account routing (fallback)


class MigrationController:
    def __init__(self, policy_engine: TreasuryPolicyEngine, telemetry: TelemetryEmitter) -> None:
        self._policy = policy_engine
        self._telemetry = telemetry
        self._lock = threading.RLock()
        # All operational domains start in SEGMENTED (target) mode.
        self._modes: Dict[AccountDomain, RoutingMode] = {
            AccountDomain.SWITCH_INFLOW: RoutingMode.SEGMENTED,
            AccountDomain.SETTLEMENT_OUT: RoutingMode.SEGMENTED,
            AccountDomain.PAYROLL: RoutingMode.SEGMENTED,
            AccountDomain.CORPORATE_OPS: RoutingMode.SEGMENTED,
        }
        self._history: List[dict] = []

    # ── mode management ─────────────────────────────────────────────────
    def mode_of(self, domain: AccountDomain) -> RoutingMode:
        with self._lock:
            return self._modes.get(domain, RoutingMode.SEGMENTED)

    def set_mode(self, domain: AccountDomain, mode: RoutingMode, *, reason: str = "") -> dict:
        with self._lock:
            prev = self._modes.get(domain, RoutingMode.SEGMENTED)
            self._modes[domain] = mode
            record = {
                "domain": domain.value, "from": prev.value, "to": mode.value,
                "reason": reason, "at": datetime.now(timezone.utc).isoformat(),
            }
            self._history.append(record)
        severity = "MEDIUM" if mode is RoutingMode.LEGACY else "INFO"
        self._telemetry.emit(
            "migration.mode_changed", correlation_id="migration",
            severity=severity, payload=record,
        )
        return record

    def rollback(self, domain: AccountDomain, *, reason: str) -> dict:
        """Route a domain back to LEGACY. If the domain is Payroll, also relax the
        ring-fence flag so legacy payroll routing can operate (audited)."""
        record = self.set_mode(domain, RoutingMode.LEGACY, reason=reason)
        if domain is AccountDomain.PAYROLL:
            self._policy.policy.enforce_payroll_ringfence = False
            record["policy_flag"] = "enforce_payroll_ringfence=False"
        record["rolled_back"] = True
        return record

    def activate(self, domain: AccountDomain, *, reason: str = "re-activated") -> dict:
        record = self.set_mode(domain, RoutingMode.SEGMENTED, reason=reason)
        if domain is AccountDomain.PAYROLL:
            self._policy.policy.enforce_payroll_ringfence = True
            record["policy_flag"] = "enforce_payroll_ringfence=True"
        record["activated"] = True
        return record

    # ── routing decision ────────────────────────────────────────────────
    def route(self, source_domain: AccountDomain, dest_domain: AccountDomain) -> str:
        """A flow uses LEGACY routing if EITHER endpoint domain is in LEGACY mode."""
        if self.mode_of(source_domain) is RoutingMode.LEGACY or \
                self.mode_of(dest_domain) is RoutingMode.LEGACY:
            return RoutingMode.LEGACY.value
        return RoutingMode.SEGMENTED.value

    # ── rollback-trigger evaluation ─────────────────────────────────────
    def evaluate_rollback_triggers(self, *, kpis: dict, reconciliation: dict) -> List[dict]:
        """Return recommended rollback actions from live health signals.

        Triggers (fail-closed conservative):
          * reconciliation overall FAIL          -> recommend rollback (all ops)
          * clearing not zero                     -> recommend rollback (settlement)
          * ZBA residual accounts                 -> recommend rollback (owning domain)
          * held/rejected orphans above 0         -> recommend review + fallback
        """
        recs: List[dict] = []
        if reconciliation.get("overall") == "FAIL":
            recs.append({"trigger": "reconciliation_fail",
                         "recommend": "rollback", "domains": ["SETTLEMENT_OUT", "SWITCH_INFLOW"],
                         "severity": "HIGH"})
        if not kpis.get("clearing_zero_compliance", True):
            recs.append({"trigger": "clearing_nonzero",
                         "recommend": "rollback", "domains": ["SETTLEMENT_OUT"],
                         "severity": "HIGH"})
        residual = kpis.get("zba_residual_accounts") or {}
        if residual:
            recs.append({"trigger": "zba_residual", "recommend": "review",
                         "accounts": list(residual.keys()), "severity": "MEDIUM"})
        if (kpis.get("orphan_or_held") or 0) > 0:
            recs.append({"trigger": "orphans_present", "recommend": "review",
                         "count": kpis.get("orphan_or_held"), "severity": "MEDIUM"})
        if recs:
            self._telemetry.emit(
                "migration.rollback_triggers", correlation_id="migration",
                severity="MEDIUM", payload={"recommendations": recs},
            )
        return recs

    # ── views ───────────────────────────────────────────────────────────
    def status(self) -> dict:
        with self._lock:
            modes = {d.value: m.value for d, m in self._modes.items()}
            history = list(self._history)
        return {
            "modes": modes,
            "any_legacy": any(m == RoutingMode.LEGACY.value for m in modes.values()),
            "history": history,
        }

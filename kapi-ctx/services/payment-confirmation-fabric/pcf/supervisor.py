"""OmegaFinalAssuranceObserver + AssuranceSupervisor + certificate
(addendum §83-§110).

* Observer (§95): watches execution vs external evidence, flags disagreement.
  Originates nothing.
* Supervisor (§96-§97): asks the standing questions, triggers safe
  observational remediation (evidence requests, cases, escalations). It may
  NEVER originate payments, reroute value, release holds, alter
  beneficiaries, override compliance, or retry ambiguous instructions.
* DeliveryFinalityCertificate (§98-§99): minted only when the vector has
  converged; machine-verifiable via proof + recorder root hashes.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .convergence import ConvergenceReport, ConvergenceState, DeliveryLeg


# ---------------------------------------------------------------------------
# §95 independent observer — disagreement between claimed and evidenced state
# ---------------------------------------------------------------------------


class AssuranceObserver:
    """Read-only. Compares what the execution layer asserts against what
    evidence demonstrates. Never originates payments or instructions."""

    def observe(
        self,
        *,
        claimed_state: Optional[str],
        conv: Optional[ConvergenceReport],
        evidence_missing_verbs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        findings: List[Dict[str, Any]] = []
        if conv is None:
            findings.append({"type": "NO_CONVERGENCE_REPORT", "severity": "HIGH"})
            return {"findings": findings, "agreement": False}
        if claimed_state == "DELIVERY_FINAL" and conv.convergence_state != ConvergenceState.DELIVERY_FINAL:
            findings.append(
                {
                    "type": "CLAIMED_FINAL_WITHOUT_CONVERGENCE",
                    "severity": "CRITICAL",
                    "claimed": claimed_state,
                    "observed": conv.convergence_state.value,
                }
            )
        if conv.violations:
            findings.append(
                {
                    "type": "CONVERGENCE_VIOLATIONS",
                    "severity": "HIGH",
                    "rules": [v.rule for v in conv.violations],
                }
            )
        for verb in evidence_missing_verbs or []:
            findings.append({"type": "EVIDENCE_MISSING", "verb": verb, "severity": "MEDIUM"})
        return {
            "findings": findings,
            "agreement": not any(f["severity"] in ("CRITICAL", "HIGH") for f in findings),
            "observedState": conv.convergence_state.value,
        }


# ---------------------------------------------------------------------------
# §96-§97 supervisor — asks the standing questions, triggers safe actions
# ---------------------------------------------------------------------------

SUPERVISOR_QUESTIONS = (
    "AWAITING_EVIDENCE",
    "STALLED",
    "HELD",
    "CONFLICTED",
    "STALE_EVIDENCE",
    "AGENT_BLIND",
    "CAPABILITY_DEGRADED",
    "RECONCILIATION_INCOMPLETE",
    "CASE_UNANSWERED",
    "DELIVERY_FINALITY_INCOMPLETE",
)


@dataclass(frozen=True)
class SupervisorAction:
    kind: str  # REQUEST_EVIDENCE | OPEN_CASE | ESCALATE | ALERT
    detail: str
    target: Optional[str] = None


class AssuranceSupervisor:
    """Drives the observational loop. Every action is observational —
    evidence requests, case opens, alerts. No financial authority (§97)."""

    def __init__(self, *, request_evidence=None, open_case=None, alert=None) -> None:
        self._request_evidence = request_evidence or (lambda **kw: None)
        self._open_case = open_case or (lambda **kw: None)
        self._alert = alert or (lambda **kw: None)

    def sweep(
        self,
        *,
        conv: Optional[ConvergenceReport],
        holds: Sequence[Mapping[str, Any]],
        stale_evidence: Sequence[Mapping[str, Any]],
        agent_blind: bool,
        capability_degraded: bool,
        open_unanswered_cases: int,
        protected: bool,
    ) -> Dict[str, Any]:
        answers: Dict[str, Any] = {}
        actions: List[SupervisorAction] = []

        awaiting = bool(conv and conv.missing_evidence_requests)
        answers["AWAITING_EVIDENCE"] = awaiting
        if awaiting:
            for verb in conv.missing_evidence_requests:
                actions.append(SupervisorAction("REQUEST_EVIDENCE", verb))
                self._request_evidence(verb=verb)

        stalled = bool(conv and conv.convergence_state in (
            ConvergenceState.CONVERGENCE_PENDING,
            ConvergenceState.PARTIALLY_CONVERGED,
        ))
        answers["STALLED"] = stalled

        held = bool(holds)
        answers["HELD"] = held
        if held and protected:
            actions.append(SupervisorAction("ALERT", "KRPT.PTA.TRANSACTION_HOLD"))
            self._alert(alert="KRPT.PTA.TRANSACTION_HOLD")

        conflicted = bool(conv and conv.violations)
        answers["CONFLICTED"] = conflicted
        if conflicted:
            actions.append(SupervisorAction("OPEN_CASE", "evidence conflict"))
            self._open_case(reason="evidence conflict")

        answers["STALE_EVIDENCE"] = bool(stale_evidence)
        if stale_evidence:
            actions.append(SupervisorAction("REQUEST_EVIDENCE", "refresh stale evidence"))

        answers["AGENT_BLIND"] = agent_blind
        if agent_blind:
            actions.append(SupervisorAction("ALERT", "KRPT.PTA.MONITORING_BLIND_SPOT"))
            self._alert(alert="KRPT.PTA.MONITORING_BLIND_SPOT")

        answers["CAPABILITY_DEGRADED"] = capability_degraded
        if capability_degraded:
            actions.append(SupervisorAction("ALERT", "EVIDENCE_SOURCE_DEGRADED"))

        recon_incomplete = bool(
            conv and conv.vector.get("endToEndReconciled") != "PROVEN"
        )
        answers["RECONCILIATION_INCOMPLETE"] = recon_incomplete
        answers["CASE_UNANSWERED"] = open_unanswered_cases > 0
        answers["DELIVERY_FINALITY_INCOMPLETE"] = bool(
            conv and conv.convergence_state != ConvergenceState.DELIVERY_FINAL
        )

        return {"answers": answers, "actions": [
            {"kind": a.kind, "detail": a.detail, "target": a.target} for a in actions
        ]}


# ---------------------------------------------------------------------------
# §98-§99 DeliveryFinalityCertificate — machine-verifiable completion record
# ---------------------------------------------------------------------------


def mint_certificate(
    *,
    payment: Mapping[str, Any],
    conv: ConvergenceReport,
    proof: Mapping[str, Any],
    recorder_ref: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """§98 — exists only at DELIVERY_FINAL; contains references + hashes,
    never raw bank payloads. Machine-verifiable via proofHash + chain root."""
    if conv.convergence_state != ConvergenceState.DELIVERY_FINAL:
        raise ValueError("certificate requires DELIVERY_FINAL — never minted otherwise")
    body = {
        "schemaVersion": "1.0",
        "certificateType": "DeliveryFinalityCertificate",
        "koreId": payment.get("kore_id"),
        "uetr": payment.get("uetr"),
        "amount": payment.get("amount"),
        "currency": payment.get("currency"),
        "bank": conv.bank_key,
        "deliveryFinalityVector": dict(conv.vector),
        "vectorDetail": conv._vector_detail(),
        "deliveryProofHash": proof.get("proofHash"),
        "flightRecorderRootHash": (recorder_ref or {}).get("headHash"),
        "settlementProofRef": _leg_ref(conv, "settlementFinal"),
        "bankGlProofRef": _leg_ref(conv, "bankGlPosted"),
        "customerLedgerProofRef": _leg_ref(conv, "customerLedgerPosted"),
        "visibilityProofRef": _leg_ref(conv, "visible"),
        "availabilityProofRef": _leg_ref(conv, "available"),
        "reconciliationProofRef": _leg_ref(conv, "endToEndReconciled"),
        "sla": conv.sla,
        "exceptionHistory": [v.rule for v in conv.violations],
        "issuedAt": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    body["certificateHash"] = hashlib.sha256(canonical.encode()).hexdigest()
    return body


def _leg_ref(conv: ConvergenceReport, leg: str) -> Optional[str]:
    res = conv.legs.get(DeliveryLeg(leg))
    if res and res.evidence:
        e = res.evidence[0]
        return e.reference or e.evidence_id
    return None


def verify_certificate(cert: Mapping[str, Any]) -> bool:
    body = dict(cert)
    h = body.pop("certificateHash", None)
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest() == h


# ---------------------------------------------------------------------------
# §61/§83/§84 — revocation, capability-change, schema-drift detection
# ---------------------------------------------------------------------------


def detect_capability_change(
    before: Mapping[str, str], after: Mapping[str, str]
) -> List[Dict[str, Any]]:
    """§83 — capability add/remove/change between profile snapshots."""
    changes = []
    for cap in set(before) | set(after):
        old, new = before.get(cap, "UNKNOWN"), after.get(cap, "UNKNOWN")
        if old != new:
            changes.append(
                {
                    "trigger": "BANK_CAPABILITY_CHANGED",
                    "capability": cap,
                    "previous": old,
                    "current": new,
                }
            )
            if old == "AVAILABLE_AUTHORISED" and new != "AVAILABLE_AUTHORISED":
                changes[-1]["trigger"] = "EVIDENCE_ACCESS_REVOKED_OR_CHANGED"  # §61
    return changes


def detect_schema_drift(response: Mapping[str, Any], expected_fields: Sequence[str]) -> Optional[Dict[str, Any]]:
    """§84 — bank response not matching the versioned schema is quarantined,
    never silently mapped."""
    missing = [f for f in expected_fields if f not in response]
    unexpected = [k for k in response if k not in expected_fields]
    if missing or unexpected:
        return {
            "type": "BANK_SCHEMA_DRIFT",
            "missingFields": missing,
            "unexpectedFields": unexpected,
            "disposition": "QUARANTINED",
        }
    return None


# ---------------------------------------------------------------------------
# §100 SLA root-cause + §108 daily assurance report
# ---------------------------------------------------------------------------

SLA_ROOT_CAUSES = (
    "KORENET",
    "NETWORK",
    "BANK_AGENT",
    "BANK_GATEWAY",
    "SETTLEMENT",
    "CORRESPONDENT",
    "BANK_CORE",
    "CUSTOMER_LEDGER",
    "CUSTOMER_CHANNEL",
    "EVIDENCE_SOURCE",
    "UNKNOWN",
)

_SEGMENT_CAUSE = {
    "bankReceived->bankAccepted": "BANK_GATEWAY",
    "bankAccepted->settlementFinal": "SETTLEMENT",
    "settlementFinal->bankGlPosted": "BANK_CORE",
    "bankGlPosted->customerLedgerPosted": "CUSTOMER_LEDGER",
    "customerLedgerPosted->visible": "CUSTOMER_CHANNEL",
    "visible->available": "BANK_CORE",
    "available->spendable": "BANK_CORE",
    "spendable->endToEndReconciled": "EVIDENCE_SOURCE",
    "settlementFinal->deliveryFinal": "UNKNOWN",
}


def classify_sla_breach(segment: str) -> str:
    return _SEGMENT_CAUSE.get(segment, "UNKNOWN")


def daily_assurance_report(
    *,
    bank_reports: Sequence[ConvergenceReport],
    stale_count: int,
    holds: Sequence[Mapping[str, Any]],
    access_gaps: Sequence[Mapping[str, Any]],
    cases: Sequence[Mapping[str, Any]],
    recorder_health: Mapping[str, Any],
) -> Dict[str, Any]:
    """§108 — per-bank operational assurance rollup."""
    total = len(bank_reports)
    final_n = sum(
        1 for r in bank_reports if r.convergence_state == ConvergenceState.DELIVERY_FINAL
    )
    breaches = sum(
        1
        for r in bank_reports
        if any(s.get("breached") for s in (r.sla or {}).get("segments", {}).values())
    )
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "payments": total,
        "deliveryFinalPct": round(100 * final_n / total, 2) if total else 0.0,
        "unresolved": total - final_n,
        "staleEvidence": stale_count,
        "holds": len(holds),
        "slaBreaches": breaches,
        "accessGaps": len(access_gaps),
        "openCases": len(cases),
        "recorderHealth": dict(recorder_health),
    }

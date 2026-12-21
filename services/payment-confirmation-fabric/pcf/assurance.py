"""Assurance layer — holds, blocking localisation, route integrity,
failover gating, peer baselines, investigation packs, cases (spec §7-§11,
§22-§40, §50-§51).

Everything here is observational: it classifies evidence already collected,
never originates payments, never bypasses a bank or compliance control, and
never infers malicious intent from delay alone (spec §26).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# §10 Blocking state model
# ---------------------------------------------------------------------------

BLOCKING_STATES = (
    "COMPLIANCE_REVIEW",
    "AML_REVIEW",
    "SANCTIONS_REVIEW",
    "FRAUD_REVIEW",
    "BANK_RISK_REVIEW",
    "ACCOUNT_RESTRICTED",
    "BENEFICIARY_RESTRICTED",
    "RAIL_RESTRICTED",
    "REGULATORY_HOLD",
    "LEGAL_HOLD",
    "TECHNICAL_HOLD",
    "LIQUIDITY_HOLD",
    "MANUAL_BANK_REVIEW",
    "UNKNOWN_HOLD",
    "UNEXPLAINED_DELAY",
    "ANOMALOUS_PROCESSING",
    "POTENTIAL_SELECTIVE_BLOCK",
    "POTENTIAL_UNAUTHORISED_INTERFERENCE",
)

# Control-classified holds — a route override may NEVER evade these (§39).
_CONTROL_HOLDS = frozenset(
    {
        "COMPLIANCE_REVIEW",
        "AML_REVIEW",
        "SANCTIONS_REVIEW",
        "FRAUD_REVIEW",
        "BANK_RISK_REVIEW",
        "ACCOUNT_RESTRICTED",
        "BENEFICIARY_RESTRICTED",
        "RAIL_RESTRICTED",
        "REGULATORY_HOLD",
        "LEGAL_HOLD",
        "MANUAL_BANK_REVIEW",
    }
)

# hold_code → blocking state. Unknown/None codes classify UNKNOWN_HOLD (§10/§34).
_HOLD_CODE_MAP = {
    "COMPLIANCE": "COMPLIANCE_REVIEW",
    "COMPLIANCE_REVIEW": "COMPLIANCE_REVIEW",
    "AML": "AML_REVIEW",
    "AML_REVIEW": "AML_REVIEW",
    "SANCTIONS": "SANCTIONS_REVIEW",
    "SANCTIONS_REVIEW": "SANCTIONS_REVIEW",
    "FRAUD": "FRAUD_REVIEW",
    "FRAUD_REVIEW": "FRAUD_REVIEW",
    "RISK": "BANK_RISK_REVIEW",
    "LEGAL": "LEGAL_HOLD",
    "LEGAL_HOLD": "LEGAL_HOLD",
    "REGULATORY": "REGULATORY_HOLD",
    "REGULATORY_HOLD": "REGULATORY_HOLD",
    "MANUAL": "MANUAL_BANK_REVIEW",
    "MANUAL_REVIEW": "MANUAL_BANK_REVIEW",
    "TECHNICAL": "TECHNICAL_HOLD",
    "LIQUIDITY": "LIQUIDITY_HOLD",
    "LIEN": "ACCOUNT_RESTRICTED",
    "ACCOUNT_RESTRICTED": "ACCOUNT_RESTRICTED",
    "RAIL": "RAIL_RESTRICTED",
    "MANUAL_OPS": "MANUAL_BANK_REVIEW",
}

# §34 hold-ageing buckets (minutes).
HOLD_AGE_BUCKETS = (
    (60, "1-4h"),
    (240, "1-4h"),
)
AGE_BUCKETS = (
    (1, "<1m"),
    (5, "1-5m"),
    (30, "5-30m"),
    (60, "30-60m"),
    (240, "1-4h"),
    (1440, "4-24h"),
    (float("inf"), ">24h"),
)


def age_bucket(minutes: float) -> str:
    for limit, label in AGE_BUCKETS:
        if minutes < limit:
            return label
    return ">24h"


def classify_hold(hold_code: Optional[str]) -> str:
    """Map a bank hold code to the §10 blocking-state vocabulary."""
    if not hold_code:
        return "UNKNOWN_HOLD"
    return _HOLD_CODE_MAP.get(str(hold_code).strip().upper(), "UNKNOWN_HOLD")


# ---------------------------------------------------------------------------
# §11 Reason provenance — never discard the original bank reason
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReasonProvenance:
    reason_code: Optional[str]
    iso_reason_code: Optional[str]
    bank_reason: Optional[str]
    decision_source: Optional[str]
    decision_time: Optional[str]
    bank_reference: Optional[str]
    policy_category: Optional[str]
    retryability: str  # RETRYABLE | NOT_RETRYABLE | UNKNOWN
    expected_resolution: Optional[str]
    raw_evidence_reference: Optional[str]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "reasonCode": self.reason_code,
            "isoReasonCode": self.iso_reason_code,
            "bankReason": self.bank_reason,
            "decisionSource": self.decision_source,
            "decisionTime": self.decision_time,
            "bankReference": self.bank_reference,
            "policyCategory": self.policy_category,
            "retryability": self.retryability,
            "expectedResolution": self.expected_resolution,
            "rawEvidenceReference": self.raw_evidence_reference,
        }


def reason_from_evidence(ev: Mapping[str, Any]) -> ReasonProvenance:
    """Extract §11 reason provenance from a reason/status evidence row,
    preserving the raw row reference and never overwriting the bank's words."""
    code = ev.get("reason_code") or ev.get("code") or ev.get("status_reason")
    iso = ev.get("iso_reason_code") or ev.get("iso_reason")
    retry = ev.get("retryability") or "UNKNOWN"
    return ReasonProvenance(
        reason_code=code,
        iso_reason_code=iso,
        bank_reason=ev.get("bank_reason") or ev.get("reason") or ev.get("description"),
        decision_source=ev.get("decision_source") or ev.get("source"),
        decision_time=ev.get("decision_time") or ev.get("at"),
        bank_reference=ev.get("bank_reference") or ev.get("reference"),
        policy_category=ev.get("policy_category"),
        retryability=str(retry).upper(),
        expected_resolution=ev.get("expected_resolution"),
        raw_evidence_reference=ev.get("evidence_id") or ev.get("id"),
    )


# ---------------------------------------------------------------------------
# §7 Balance awareness — corroborating evidence only, never a sole proof
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BalanceDelta:
    account: str
    currency: str
    ledger_before: Optional[str]
    ledger_after: Optional[str]
    available_before: Optional[str]
    available_after: Optional[str]
    pending: Optional[str]
    reserved: Optional[str]
    held: Optional[str]
    delta: Optional[str]
    source: str
    captured_at: str
    corroborates: bool  # True only if direction/magnitude consistent w/ payment
    note: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "account": self.account,
            "currency": self.currency,
            "ledgerBalanceBefore": self.ledger_before,
            "ledgerBalanceAfter": self.ledger_after,
            "availableBalanceBefore": self.available_before,
            "availableBalanceAfter": self.available_after,
            "pendingBalance": self.pending,
            "reservedBalance": self.reserved,
            "heldBalance": self.held,
            "delta": self.delta,
            "source": self.source,
            "capturedAt": self.captured_at,
            "corroborates": self.corroborates,
            "note": self.note,
        }


def balance_deltas(
    statements: Sequence[Mapping[str, Any]], *, direction: str, amount: Optional[str]
) -> List[BalanceDelta]:
    """Corroborate via statement opening/closing balances.

    A delta whose sign matches the payment direction and magnitude marks
    ``corroborates=True`` — supporting evidence only. Balance delta alone can
    NEVER identify or prove a payment (spec §7).
    """
    out: List[BalanceDelta] = []
    expected = None
    try:
        expected = float(amount) if amount is not None else None
    except (TypeError, ValueError):
        expected = None
    for s in statements:
        try:
            open_b = float(s.get("opening_balance")) if s.get("opening_balance") else None
            close_b = float(s.get("closing_balance")) if s.get("closing_balance") else None
        except (TypeError, ValueError):
            continue
        if open_b is None or close_b is None:
            continue
        delta = round(close_b - open_b, 6)
        sign_ok = (direction == "OUT" and delta < 0) or (direction == "IN" and delta > 0)
        mag_ok = expected is None or abs(abs(delta) - expected) <= max(expected * 0.001, 0.01)
        out.append(
            BalanceDelta(
                account=str(s.get("account", "")),
                currency=str(s.get("currency", "")),
                ledger_before=str(open_b),
                ledger_after=str(close_b),
                available_before=None,
                available_after=None,
                pending=None,
                reserved=None,
                held=None,
                delta=str(delta),
                source=f"settlement.inward_statements/{s.get('statement_id', '')}",
                captured_at=str(s.get("statement_date", "")),
                corroborates=sign_ok and mag_ok,
                note="CORROBORATING_ONLY"
                if sign_ok and mag_ok
                else "DELTA_NOT_PAYMENT_SPECIFIC",
            )
        )
    return out


# ---------------------------------------------------------------------------
# §22 Blocking localisation — where did the pipeline stall?
# ---------------------------------------------------------------------------

BOUNDARIES = (
    "KORENET",
    "EDGE_NODE",
    "BANK_AGENT",
    "BANK_GATEWAY",
    "BANK_POLICY_ENGINE",
    "BANK_CORE",
    "SETTLEMENT",
    "CORRESPONDENT",
    "DESTINATION_BANK",
    "CUSTOMER_LEDGER",
    "CUSTOMER_CHANNEL",
    "AVAILABLE_BALANCE",
)

# Delivery vector leg → boundary where it proves out.
_LEG_BOUNDARY = {
    "bankReceived": "BANK_GATEWAY",
    "bankAccepted": "BANK_POLICY_ENGINE",
    "settlementFinal": "SETTLEMENT",
    "bankGlPosted": "BANK_CORE",
    "customerLedgerPosted": "CUSTOMER_LEDGER",
    "visible": "CUSTOMER_CHANNEL",
    "available": "AVAILABLE_BALANCE",
    "spendable": "AVAILABLE_BALANCE",
    "sourceReconciled": "KORENET",
    "destinationReconciled": "DESTINATION_BANK",
    "endToEndReconciled": "KORENET",
}

_CAUSAL_BOUNDARY_ORDER = (
    "bankReceived",
    "bankAccepted",
    "settlementFinal",
    "bankGlPosted",
    "customerLedgerPosted",
    "visible",
    "available",
    "spendable",
)


def localise_blocking(vector: Mapping[str, str]) -> Dict[str, Optional[str]]:
    """Return LAST_AUTHORITATIVE_SUCCESSFUL_BOUNDARY and
    FIRST_FAILED_OR_UNCONFIRMED_BOUNDARY from the causal leg chain (§22)."""
    last_ok = "KORENET"  # payment exists → KoreNet boundary succeeded
    first_failed: Optional[str] = None
    for leg in _CAUSAL_BOUNDARY_ORDER:
        state = vector.get(leg)
        if state == "PROVEN":
            last_ok = _LEG_BOUNDARY[leg]
            continue
        if state == "REFUTED":
            first_failed = first_failed or _LEG_BOUNDARY[leg]
            break
        if state in ("UNOBSERVED", "UNAVAILABLE", "RESTRICTED"):
            first_failed = first_failed or _LEG_BOUNDARY[leg]
            break
    return {
        "lastAuthoritativeSuccessfulBoundary": last_ok,
        "firstFailedOrUnconfirmedBoundary": first_failed,
    }


# ---------------------------------------------------------------------------
# §36-§40 Route integrity + failover safety
# ---------------------------------------------------------------------------

ROUTE_FIELDS = ("bank", "rail", "endpoint", "agent", "jurisdiction", "postingPath")


def detect_route_mutation(
    planned: Optional[Mapping[str, Any]], actual: Optional[Mapping[str, Any]]
) -> Optional[Dict[str, Any]]:
    """§36 — compare planned vs actual route; unexplained change → mutation."""
    if not planned or not actual:
        return None
    changed = {
        f: {"planned": planned.get(f), "actual": actual.get(f)}
        for f in ROUTE_FIELDS
        if planned.get(f) is not None
        and actual.get(f) is not None
        and str(planned.get(f)) != str(actual.get(f))
    }
    if not changed:
        return None
    return {
        "trigger": "KRPT.PTA.ROUTE_MUTATION",
        "changedFields": changed,
        "plannedRoute": dict(planned),
        "actualRoute": dict(actual),
        "explanation": "UNEXPLAINED",
    }


@dataclass(frozen=True)
class FailoverDecision:
    permitted: bool
    outcome: str  # PERMITTED_TECHNICAL | MANUAL_REVIEW | BLOCKED
    reason: str


def evaluate_failover(
    *,
    bank_accepted: str,  # vector state: PROVEN | REFUTED | UNOBSERVED | ...
    settlement_final: str,
    hold_state: Optional[str],
    value_movement: bool,
) -> FailoverDecision:
    """§38-§40 — safe technical failover gate.

    Failover is only permitted when authoritative evidence shows the original
    instruction was NOT financially accepted, NOT settled, and NO value moved.
    Ambiguous acceptance → MANUAL_REVIEW, never auto-resend. A legitimate
    control hold is never something a route may evade — it escalates instead.
    """
    if hold_state in _CONTROL_HOLDS:
        return FailoverDecision(
            False, "BLOCKED", f"LEGITIMATE_CONTROL_HOLD_{hold_state}_NO_ROUTE_EVASION"
        )
    if value_movement:
        return FailoverDecision(False, "BLOCKED", "VALUE_MOVEMENT_OBSERVED_DUPLICATE_RISK")
    # §38: authoritative rejection proves NOT_ACCEPTED — an unobserved
    # settlement leg is then consistent with no value movement, not ambiguous.
    if bank_accepted == "REFUTED" and settlement_final != "PROVEN":
        return FailoverDecision(
            True, "PERMITTED_TECHNICAL", "NOT_ACCEPTED_NOT_SETTLED_NO_VALUE_MOVEMENT"
        )
    if bank_accepted == "UNOBSERVED" or settlement_final == "UNOBSERVED":
        return FailoverDecision(
            False, "MANUAL_REVIEW", "AMBIGUOUS_ACCEPTANCE_NEVER_AUTO_RESEND"
        )
    if bank_accepted == "PROVEN" or settlement_final == "PROVEN":
        return FailoverDecision(
            False, "BLOCKED", "ACCEPTED_OR_SETTLED_RESEND_WOULD_DUPLICATE"
        )
    return FailoverDecision(False, "MANUAL_REVIEW", "INSUFFICIENT_EVIDENCE")


# ---------------------------------------------------------------------------
# §24-§29 Peer baseline + selective-treatment detection
# ---------------------------------------------------------------------------

LATENCY_SEGMENTS = (
    "intentToInstruction",
    "instructionToBankAcceptance",
    "bankAcceptanceToSettlement",
    "settlementToGl",
    "glToCustomerLedger",
    "customerLedgerToVisible",
    "visibleToAvailable",
    "availableToSpendable",
    "spendableToReconciled",
    "settlementToDeliveryFinal",
)

RATE_METRICS = (
    "holdRate",
    "manualReviewRate",
    "rejectionRate",
    "returnRate",
    "unknownHoldRate",
    "slaBreachRate",
)

_MIN_SAMPLE = 5  # statistically meaningful floor (§25)
_DEVIATION_SIGMA = 2.0


def _percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100) * (len(ordered) - 1)))))
    return ordered[idx]


def peer_baseline(
    samples: Sequence[Mapping[str, Any]], *, segment: str
) -> Optional[Dict[str, float]]:
    """P50/P95/P99 baseline over comparable transactions (§24).

    Callers must pre-match comparables on bank/rail/currency/jurisdiction/
    amount-band/transaction-type — comparing instant payments to
    cross-border correspondents is explicitly invalid (§28).
    """
    values = [float(s[segment]) for s in samples if s.get(segment) is not None]
    if len(values) < _MIN_SAMPLE:
        return None
    return {
        "n": float(len(values)),
        "p50": _percentile(values, 50),
        "p95": _percentile(values, 95),
        "p99": _percentile(values, 99),
        "mean": statistics.fmean(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
    }


def cohort_comparison(
    protected_samples: Sequence[Mapping[str, Any]],
    baseline_samples: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """§25 — compare protected cohort metrics against comparable traffic.

    Emits evidence-graded anomalies only: deviations are flagged with the
    sample sizes and sigma, never attributed to intent (§26).
    """
    out: Dict[str, Any] = {"protectedN": len(protected_samples), "baselineN": len(baseline_samples)}
    anomalies: List[Dict[str, Any]] = []
    for seg in LATENCY_SEGMENTS:
        base = peer_baseline(baseline_samples, segment=seg)
        vals = [float(s[seg]) for s in protected_samples if s.get(seg) is not None]
        if not base or not vals:
            continue
        obs = statistics.fmean(vals)
        sigma = (obs - base["mean"]) / base["stdev"] if base["stdev"] else 0.0
        out[f"{seg}Latency"] = {"observedMean": obs, "baseline": base, "sigma": round(sigma, 2)}
        if sigma >= _DEVIATION_SIGMA and len(vals) >= _MIN_SAMPLE:
            anomalies.append(
                {
                    "metric": seg,
                    "observedMean": obs,
                    "baselineMean": base["mean"],
                    "sigma": round(sigma, 2),
                    "n": len(vals),
                    "classification": "ANOMALY_DETECTED",
                }
            )
    for metric in RATE_METRICS:
        base_vals = [float(s[metric]) for s in baseline_samples if s.get(metric) is not None]
        prot_vals = [float(s[metric]) for s in protected_samples if s.get(metric) is not None]
        if len(base_vals) < _MIN_SAMPLE or len(prot_vals) < _MIN_SAMPLE:
            continue
        base_rate = statistics.fmean(base_vals)
        prot_rate = statistics.fmean(prot_vals)
        out[metric] = {"protected": prot_rate, "baseline": base_rate}
        if base_rate > 0 and prot_rate >= 2 * base_rate and prot_rate - base_rate >= 0.05:
            anomalies.append(
                {
                    "metric": metric,
                    "protectedRate": prot_rate,
                    "baselineRate": base_rate,
                    "classification": "ANOMALY_DETECTED",
                }
            )
    out["anomalies"] = anomalies
    # §26 — POTENTIAL_SELECTIVE_BLOCK only on sustained multi-metric deviation.
    sustained = len({a["metric"] for a in anomalies}) >= 2
    out["classification"] = (
        "POTENTIAL_SELECTIVE_BLOCK" if sustained else ("ANOMALY_DETECTED" if anomalies else "NORMAL")
    )
    out["note"] = (
        "Statistical deviation evidence only — no intent inferred. "
        "Alternative explanations must be checked before escalation (§29)."
    )
    return out


# §29 alternative explanations to check before any selective-treatment call.
ALTERNATIVE_EXPLANATIONS = (
    "BANK_OUTAGE",
    "RAIL_OUTAGE",
    "AMOUNT_LIMIT",
    "CUT_OFF",
    "JURISDICTION",
    "CURRENCY",
    "BENEFICIARY_BANK",
    "COMPLIANCE_REVIEW",
    "LIQUIDITY",
    "ACCOUNT_RESTRICTION",
    "CREDENTIAL_FAILURE",
    "NETWORK_FAILURE",
    "MESSAGE_BACKLOG",
    "MAINTENANCE",
)


def explanation_checklist(
    anomaly: Mapping[str, Any], context: Mapping[str, Any]
) -> Dict[str, Any]:
    """§29 — evaluate mundane explanations before escalation."""
    results = []
    for expl in ALTERNATIVE_EXPLANATIONS:
        key = expl.lower()
        evidence = context.get(key)
        results.append(
            {
                "explanation": expl,
                "evidencePresent": evidence is not None,
                "verdict": "PLAUSIBLE" if evidence else "NO_EVIDENCE",
                "detail": evidence,
            }
        )
    plausible = [r["explanation"] for r in results if r["verdict"] == "PLAUSIBLE"]
    return {
        "anomaly": anomaly.get("metric"),
        "checks": results,
        "plausibleAlternatives": plausible,
        "escalate": not plausible,
    }


# ---------------------------------------------------------------------------
# §30-§33 Evidence packs, investigation package, case management
# ---------------------------------------------------------------------------

CASE_STATES = (
    "CASE_OPENED",
    "EVIDENCE_CAPTURED",
    "BANK_NOTIFIED",
    "BANK_ACKNOWLEDGED",
    "INVESTIGATING",
    "RESPONSE_RECEIVED",
    "REMEDIATED",
    "RECONCILED",
    "CASE_CLOSED",
)
# forward-only transitions (CASE_CLOSED is terminal)
_CASE_ORDER = {s: i for i, s in enumerate(CASE_STATES)}


@dataclass
class Case:
    case_id: str
    payment_key: str
    protected_entity: Optional[str]
    state: str = "CASE_OPENED"
    opened_at: str = ""
    history: List[Dict[str, Any]] = field(default_factory=list)
    evidence_links: List[str] = field(default_factory=list)
    escalations: List[Dict[str, Any]] = field(default_factory=list)

    def transition(self, to_state: str, *, actor: str, at: Optional[str] = None, note: str = "") -> bool:
        """Forward-only case transitions; CASE_CLOSED is terminal."""
        if to_state not in _CASE_ORDER or self.state == "CASE_CLOSED":
            return False
        if _CASE_ORDER[to_state] <= _CASE_ORDER[self.state]:
            return False
        stamp = at or datetime.now(timezone.utc).isoformat()
        self.history.append({"from": self.state, "to": to_state, "at": stamp, "actor": actor, "note": note})
        self.state = to_state
        return True

    def escalate(self, level: str, *, actor: str, at: Optional[str] = None) -> None:
        self.escalations.append(
            {"level": level, "at": at or datetime.now(timezone.utc).isoformat(), "actor": actor}
        )

    def as_dict(self) -> Dict[str, Any]:
        return {
            "caseId": self.case_id,
            "paymentKey": self.payment_key,
            "protectedEntity": self.protected_entity,
            "state": self.state,
            "openedAt": self.opened_at,
            "history": list(self.history),
            "evidenceLinks": list(self.evidence_links),
            "escalations": list(self.escalations),
        }


class CaseRegister:
    """In-process case store — persistence via Flight Recorder events."""

    def __init__(self) -> None:
        self._cases: Dict[str, Case] = {}
        self._by_payment: Dict[str, str] = {}

    def open(
        self,
        payment_key: str,
        *,
        protected_entity: Optional[str] = None,
        actor: str = "assurance-engine",
    ) -> Case:
        existing = self._by_payment.get(payment_key)
        if existing:
            return self._cases[existing]
        case = Case(
            case_id=f"CASE-{len(self._cases) + 1:06d}",
            payment_key=payment_key,
            protected_entity=protected_entity,
            opened_at=datetime.now(timezone.utc).isoformat(),
        )
        self._cases[case.case_id] = case
        self._by_payment[payment_key] = case.case_id
        return case

    def get(self, case_id: str) -> Optional[Case]:
        return self._cases.get(case_id)

    def for_payment(self, payment_key: str) -> Optional[Case]:
        cid = self._by_payment.get(payment_key)
        return self._cases.get(cid) if cid else None

    def all(self) -> List[Case]:
        return list(self._cases.values())


def sla_evidence_pack(
    *,
    payment_key: str,
    vector: Mapping[str, Any],
    sla_report: Mapping[str, Any],
    proof_ref: Optional[Mapping[str, Any]],
    holds: Sequence[Mapping[str, Any]],
    balances: Sequence[Mapping[str, Any]],
    reasons: Sequence[Mapping[str, Any]],
    baseline: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """§30 BankSlaEvidencePack — the complete breach dossier."""
    return {
        "kind": "BankSlaEvidencePack",
        "paymentKey": payment_key,
        "flightRecorderRef": proof_ref,
        "deliveryVector": dict(vector),
        "slaCalculations": dict(sla_report),
        "holdEvidence": list(holds),
        "balanceEvidence": list(balances),
        "reasonCodes": list(reasons),
        "baselineComparison": baseline,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


def investigation_package(
    *,
    payment_key: str,
    payment: Mapping[str, Any],
    vector: Mapping[str, Any],
    boundaries: Mapping[str, Any],
    holds: Sequence[Mapping[str, Any]],
    reasons: Sequence[Mapping[str, Any]],
    sla_report: Mapping[str, Any],
    baseline: Optional[Mapping[str, Any]],
    anomalies: Sequence[Mapping[str, Any]],
    config_snapshot: Mapping[str, Any],
    proof_ref: Optional[Mapping[str, Any]],
    route_mutation: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """§31 ProtectedTransactionInvestigationPackage."""
    return {
        "kind": "ProtectedTransactionInvestigationPackage",
        "paymentKey": payment_key,
        "whatWasSent": {
            "amount": payment.get("amount"),
            "currency": payment.get("currency"),
            "debtor": payment.get("debtor_name"),
            "creditor": payment.get("creditor_name"),
            "rail": payment.get("rail"),
            "submittedAt": payment.get("submitted_at"),
        },
        "route": {
            "intendedRail": payment.get("rail"),
            "actualRail": payment.get("actual_rail", payment.get("rail")),
            "mutation": route_mutation,
        },
        "deliveryVector": dict(vector),
        "holdStatus": list(holds),
        "bankReasons": list(reasons),
        "lastSuccessfulBoundary": boundaries.get("lastAuthoritativeSuccessfulBoundary"),
        "firstFailedBoundary": boundaries.get("firstFailedOrUnconfirmedBoundary"),
        "comparableBaseline": baseline,
        "sla": dict(sla_report),
        "anomalies": list(anomalies),
        "configSnapshot": dict(config_snapshot),
        "flightRecorderHash": (proof_ref or {}).get("headHash"),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }

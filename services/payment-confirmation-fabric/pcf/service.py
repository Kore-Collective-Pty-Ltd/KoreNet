"""Assurance orchestration — binds engine.evaluate output to the addendum
layer: protected-cohort resolution, hold/blocking classification, balance
corroboration, blocking localisation, route integrity, flight recording.

Pure orchestration over collected evidence — no I/O beyond the recorder's
optional JSONL sink. Imported lazily by app.py so unit tests can exercise it
without a database.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from . import (
    assurance,
    authority,
    dataestate,
    engine,
    evidence_access,
    lifecycle_ops,
    messaging,
    norecredit,
    protected,
)
from .assurance import CaseRegister
from .convergence import ConvergenceReport, DeliveryLeg, LegState, evaluate_convergence
from .flightrecorder import RecorderRegistry
from .gateway import BankEvidenceGateway, EvidenceVault, resolve_missing
from .opsmessaging import BankOperationsMessagingGateway
from .state_mssql import STATE as OPERATIONAL_STATE
from .state_mssql import OperationalState
from .twin import (
    GlobalDuplicateValueGuard,
    ReturnReversalTracker,
    TransactionTwin,
    build_twin,
)

# Process-level registries — the flight recorder is the forensic spine (§13).
RECORDERS = RecorderRegistry()
CASES = None
VAULT = EvidenceVault()
ACCESS_REQUESTS = evidence_access.AccessRequestRegister()
_ACCESS: Optional[evidence_access.EvidenceAccessRegistry] = None
_ACCESS_ERROR: Optional[str] = None
GATEWAY: Optional[BankEvidenceGateway] = None
OPS = BankOperationsMessagingGateway(case_register=OPERATIONAL_STATE.ops_cases)
DUP_GUARD = GlobalDuplicateValueGuard()
RETURN_TRACKER = ReturnReversalTracker()
_PTA: Optional[protected.ProtectedAssuranceRegistry] = None
_PTA_ERROR: Optional[str] = None
_NO_RECREDIT: Optional[norecredit.NoRecreditRegister] = None
_NO_RECREDIT_ERROR: Optional[str] = None


def persist_transaction_twin(
    payment_key: str,
    correlation_id: str,
    *,
    collect: Callable[[str], Tuple[Dict[str, Any], Dict[str, Any]]],
    state: OperationalState = OPERATIONAL_STATE,
) -> TransactionTwin:
    """Fence concurrent computation, not upstream event order.

    The collector currently supplies no cross-plane revision or completeness
    token. Storage CAS cannot establish freshness of its evidence snapshot.
    """
    from .profiles import profile_for_payment

    baseline = state.twin_version(payment_key)
    payment, evidence = collect(payment_key)
    if not payment:
        raise KeyError("payment not found")
    convergence = evaluate_convergence(
        payment,
        evidence,
        profile_for_payment(payment),
        engine.evaluate(payment, evidence),
    )
    current = build_twin(payment_key, convergence)
    state.save_twin(current, correlation_id, expected_version=baseline)
    return current


def access_registry() -> (
    Tuple[Optional[evidence_access.EvidenceAccessRegistry], Optional[str]]
):
    """Load bank evidence-access profiles once; failure reported, never silent."""
    global _ACCESS, _ACCESS_ERROR, GATEWAY
    if _ACCESS is None and _ACCESS_ERROR is None:
        try:
            _ACCESS = evidence_access.EvidenceAccessRegistry.load()
            GATEWAY = BankEvidenceGateway(
                _ACCESS, vault=VAULT, requests=ACCESS_REQUESTS
            )
        except Exception as exc:
            _ACCESS_ERROR = str(exc)
    return _ACCESS, _ACCESS_ERROR


def gateway() -> Optional[BankEvidenceGateway]:
    access_registry()
    return GATEWAY


_AUTHORITY: Optional[authority.AuthoritativeEvidenceRegistry] = None
_AUTHORITY_ERROR: Optional[str] = None
SAFETY = authority.SafetyControls()
EFFECT_LOCK = authority.FinancialEffectLock()


def authority_registry() -> (
    Tuple[Optional[authority.AuthoritativeEvidenceRegistry], Optional[str]]
):
    """§112 authority registry — config-declared, never self-declared."""
    global _AUTHORITY, _AUTHORITY_ERROR
    if _AUTHORITY is None and _AUTHORITY_ERROR is None:
        try:
            _AUTHORITY = authority.AuthoritativeEvidenceRegistry.load()
        except Exception as exc:
            _AUTHORITY_ERROR = str(exc)
    return _AUTHORITY, _AUTHORITY_ERROR


# E15-E21 operational singletons
CLOCK_MONITOR = lifecycle_ops.ClockIntegrityMonitor()
ATTESTATION = lifecycle_ops.BankCapabilityAttestationScheduler()
DEPLOY_CORRELATION = lifecycle_ops.DeploymentChangeCorrelationEngine()
RETENTION = lifecycle_ops.EvidenceRetentionExecutor()
INBOX = messaging.DurableInbox()
OUTBOX = messaging.DurableOutbox()

# Amendment A5/A22/A24 — data authority machinery
CUTOVER = dataestate.CutoverStateMachine()
POSTGRES_WATCHER = dataestate.PostgresDependencyWatcher(CUTOVER)


def data_authority_registry() -> (
    Tuple[Optional[dataestate.ProductionDataAuthorityRegistry], Optional[str]]
):
    global _DATA_AUTHORITY, _DATA_AUTHORITY_ERROR
    if _DATA_AUTHORITY is None and _DATA_AUTHORITY_ERROR is None:
        try:
            _DATA_AUTHORITY = dataestate.ProductionDataAuthorityRegistry.load()
        except Exception as exc:
            _DATA_AUTHORITY_ERROR = str(exc)
    return _DATA_AUTHORITY, _DATA_AUTHORITY_ERROR


_DATA_AUTHORITY: Optional[dataestate.ProductionDataAuthorityRegistry] = None
_DATA_AUTHORITY_ERROR: Optional[str] = None


def pta_registry() -> (
    Tuple[Optional[protected.ProtectedAssuranceRegistry], Optional[str]]
):
    """Load the protected cohort once; failure is reported, never silent."""
    global _PTA, _PTA_ERROR
    if _PTA is None and _PTA_ERROR is None:
        try:
            _PTA = protected.ProtectedAssuranceRegistry.load()
        except Exception as exc:  # config unreadable -> MONITORING_BLIND_SPOT
            _PTA_ERROR = str(exc)
    return _PTA, _PTA_ERROR


def no_recredit_registry() -> (
    Tuple[Optional[norecredit.NoRecreditRegister], Optional[str]]
):
    """Load the NO_RECREDIT register once; failure is reported, never silent."""
    global _NO_RECREDIT, _NO_RECREDIT_ERROR
    if _NO_RECREDIT is None and _NO_RECREDIT_ERROR is None:
        try:
            _NO_RECREDIT = norecredit.NoRecreditRegister.load()
        except Exception as exc:
            _NO_RECREDIT_ERROR = str(exc)
    return _NO_RECREDIT, _NO_RECREDIT_ERROR


def _payment_attrs(payment: Mapping[str, Any]) -> Dict[str, Any]:
    """Normalise identifier-bearing fields the cohort matcher consumes.
    Also pulls configured identifiers out of metadata_json when present."""
    attrs = {
        "kore_id": payment.get("kore_id"),
        "uetr": payment.get("uetr"),
        "payer_identifier": payment.get("payer_identifier"),
        "payee_identifier": payment.get("payee_identifier"),
        "sending_account": payment.get("sending_account"),
        "receiving_account": payment.get("receiving_account"),
    }
    meta = payment.get("metadata_json") or payment.get("metadata") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except (TypeError, ValueError):
            meta = {}
    if isinstance(meta, Mapping):
        for k in ("employeeId", "beneficiaryId", "koreId", "entityId", "orgId"):
            if meta.get(k) and not attrs.get("payer_identifier"):
                attrs["payer_identifier"] = meta[k]
    return attrs


def _vector_signature(rep: ConvergenceReport) -> str:
    return hashlib.sha256(json.dumps(rep.vector, sort_keys=True).encode()).hexdigest()[
        :16
    ]


def evaluate_assurance(
    payment: Mapping[str, Any],
    ev: Mapping[str, Any],
    report: Any,
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Enrich a ConfirmationReport with the assurance layer.

    Returns the assurance block; also enriches ``report.convergence``
    (protected entity, blocking state, boundaries, recorder ref) and appends
    recorder events on material state changes.
    """
    now = now or datetime.now(timezone.utc)
    conv: Optional[ConvergenceReport] = getattr(report, "convergence", None)
    key = str(payment.get("uetr") or payment.get("kore_id") or report.payment_id)

    # ---- protected cohort resolution (exact identifiers only, §1)
    pta, pta_err = pta_registry()
    match = pta.resolve(_payment_attrs(payment)) if pta else None

    # ---- flight recorder (§13-§18) — record on material change only
    rec = RECORDERS.for_payment(
        key,
        identity={
            "koreId": payment.get("kore_id"),
            "uetr": payment.get("uetr"),
            "correlationId": payment.get("correlation_id") or payment.get("uetr"),
            "endToEndId": payment.get("end_to_end_id"),
            "transactionId": payment.get("id"),
        },
        config_snapshot={
            "ptaConfigHash": pta.config_hash if pta else None,
            "ptaConfigError": pta_err,
        },
    )
    if conv is not None:
        sig = _vector_signature(conv)
        if rec._events and rec._events[-1].payload.get("vectorSignature") != sig:
            rec.record(
                "CONVERGENCE_EVAL",
                {
                    "convergenceState": conv.convergence_state.value,
                    "vector": dict(conv.vector),
                    "vectorSignature": sig,
                    "violations": [v.rule for v in conv.violations],
                },
                actor="pcf.assurance",
            )

    # ---- holds / blocking (§8-§11, §34)
    holds: list = []
    for pv in ev.get("posting_visibility", []) or []:
        code = pv.get("hold_code")
        if not code:
            continue
        first_seen = str(pv.get("hold_placed_at") or pv.get("last_checked_at") or "")
        age_min = _age_minutes(first_seen, now)
        holds.append(
            {
                "state": assurance.classify_hold(code),
                "holdCode": code,
                "bankReason": pv.get("hold_reason"),
                "firstSeenAt": first_seen,
                "lastSeenAt": str(pv.get("last_checked_at") or ""),
                "ageMinutes": age_min,
                "ageBucket": assurance.age_bucket(age_min),
                "releaseOrExpiry": pv.get("hold_release_date"),
                "source": f"settlement.posting_visibility:{pv.get('id')}",
            }
        )
    for sv in ev.get("payment_status_view", []) or []:
        if sv.get("hold_code"):
            first_seen = str(sv.get("refreshed_at") or "")
            age_min = _age_minutes(first_seen, now)
            holds.append(
                {
                    "state": assurance.classify_hold(sv.get("hold_code")),
                    "holdCode": sv.get("hold_code"),
                    "firstSeenAt": first_seen,
                    "ageMinutes": age_min,
                    "ageBucket": assurance.age_bucket(age_min),
                    "source": f"settlement.payment_status_view:{sv.get('payment_id')}",
                }
            )
    blocking_state = holds[0]["state"] if holds else None

    # ---- reason provenance (§11)
    reasons = [
        assurance.reason_from_evidence(r).as_dict()
        for r in (ev.get("reason_records") or [])
    ]

    # ---- balance corroboration (§7) — supporting evidence only
    balances = [
        b.as_dict()
        for b in assurance.balance_deltas(
            ev.get("inward_statements") or [],
            direction=str(payment.get("direction") or "OUT"),
            amount=str(payment.get("amount") or ""),
        )
    ]

    # ---- route integrity (§36)
    planned = {
        "bank": payment.get("destination_bank") or payment.get("creditor_agent_bic"),
        "rail": payment.get("rail") or payment.get("payment_rail"),
        "endpoint": payment.get("route_endpoint"),
    }
    actual = {
        "bank": payment.get("actual_bank") or payment.get("executing_bank"),
        "rail": payment.get("actual_rail"),
        "endpoint": payment.get("actual_endpoint"),
    }
    route_mutation = assurance.detect_route_mutation(planned, actual)
    if route_mutation:
        rec.record("ROUTE_MUTATION", route_mutation, actor="pcf.assurance")

    # ---- blocking localisation (§22) + failover gate (§38-§40)
    boundaries = assurance.localise_blocking(conv.vector if conv else {})
    failover = assurance.evaluate_failover(
        bank_accepted=(conv.vector.get("bankAccepted") if conv else "UNOBSERVED"),
        settlement_final=(conv.vector.get("settlementFinal") if conv else "UNOBSERVED"),
        hold_state=blocking_state,
        value_movement=bool(
            conv and conv.vector.get("settlementFinal") == LegState.PROVEN.value
        )
        or bool(ev.get("settlement_confirmations")),
    )

    # ---- enrich the convergence report for downstream consumers
    if conv is not None:
        conv.protected_entity = match.entity.entity_id if match else None
        conv.blocking_state = blocking_state
        conv.hold_reason = (
            {
                "holdCode": holds[0].get("holdCode"),
                "bankReason": holds[0].get("bankReason"),
                "ageBucket": holds[0].get("ageBucket"),
            }
            if holds
            else None
        )
        conv.boundaries = boundaries
        conv.flight_recorder_ref = rec.proof_reference()

    # ---- §78 duplicate-value guard position on this evidence
    dup = DUP_GUARD.check(
        bank_accepted=(conv.vector.get("bankAccepted") if conv else "UNOBSERVED"),
        settlement_final=(conv.vector.get("settlementFinal") if conv else "UNOBSERVED"),
        value_movement_observed=bool(
            conv and conv.vector.get("settlementFinal") == LegState.PROVEN.value
        ),
        ambiguous_acceptance=bool(
            conv
            and conv.vector.get("bankAccepted") == "UNOBSERVED"
            and conv.vector.get("bankReceived") == "PROVEN"
        ),
    )

    # ---- rule 24 NO_RECREDIT register — overrides the guard, fails closed
    nr, nr_err = no_recredit_registry()
    no_recredit = nr.check(payment) if nr else None
    if no_recredit and dup["decision"] != "DO_NOT_RESUBMIT":
        dup = {
            "decision": no_recredit["decision"],
            "reason": no_recredit["reason"],
            "noRecreditCase": no_recredit["caseId"],
        }
    elif nr_err and dup["decision"] == "SAFE_TO_PROPOSE":
        dup = {
            "decision": "MANUAL_REVIEW",
            "reason": "NO_RECREDIT_REGISTER_UNAVAILABLE",
        }
    if no_recredit and not any(
        e.event_type == "NO_RECREDIT_MATCH" for e in rec._events
    ):
        rec.record("NO_RECREDIT_MATCH", no_recredit, actor="pcf.assurance")

    # ---- §43 missing-evidence resolution verbs (machine-first)
    missing_resolution = resolve_missing(conv.vector) if conv else []

    # ---- §3 zero silent failure: protected + UNKNOWN escalates immediately
    zero_silent = None
    if match and conv and conv.convergence_state.value in ("NOT_CONVERGED",):
        if not any(legs.state != LegState.UNOBSERVED for legs in conv.legs.values()):
            zero_silent = {
                "alert": "KRPT.PTA.MONITORING_BLIND_SPOT",
                "detail": "protected transaction without observable evidence — immediate escalation",
            }
            rec.record("OBSERVABILITY_FAILURE", zero_silent, actor="pcf.assurance")

    # ---- case linkage (§32): unresolved protected exceptions open a case
    cases = CASES if CASES is not None else OPERATIONAL_STATE.cases()
    case = cases.for_payment(key)
    if (
        match
        and case is None
        and (blocking_state or (conv and conv.violations) or zero_silent)
    ):
        case = cases.open(key, protected_entity=match.entity.entity_id)
        case.transition(
            "EVIDENCE_CAPTURED",
            actor="pcf.assurance",
            note="auto-opened on protected exception",
        )

    return {
        "protected": bool(match),
        "protectedEntity": (
            {
                "entityId": match.entity.entity_id,
                "displayName": match.entity.display_name,
                "matchedKind": match.matched_kind,
                "matchedIdentifier": match.matched_identifier_masked,
                "escalationClass": match.entity.escalation_class,
            }
            if match
            else None
        ),
        "ptaConfig": {
            "version": pta.version if pta else None,
            "configHash": pta.config_hash if pta else None,
            "loadError": pta_err,
        },
        "blockingState": blocking_state,
        "holds": holds,
        "reasonProvenance": reasons,
        "balanceCorroboration": balances,
        "boundaries": boundaries,
        "routeMutation": route_mutation,
        "failover": {
            "permitted": failover.permitted,
            "outcome": failover.outcome,
            "reason": failover.reason,
        },
        "zeroSilentFailureAlert": zero_silent,
        "duplicateGuard": dup,
        "noRecredit": {
            "match": no_recredit,
            "configHash": nr.config_hash if nr else None,
            "loadError": nr_err,
        },
        "missingEvidenceResolution": missing_resolution,
        "flightRecorder": rec.proof_reference(),
        "case": case.as_dict() if case else None,
    }


def _age_minutes(first_seen: str, now: datetime) -> float:
    if not first_seen:
        return 0.0
    try:
        dt = datetime.fromisoformat(first_seen.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 60)
    except ValueError:
        return 0.0

"""Ledger Live Bridge HTTP surface (mounted into the PCF app).

Ingest endpoints require a VERIFIED fleet principal (RS256 JWT, optionally
LICK-signed). The verified ``sub`` is the source id used for authority
ceilings — a caller can never name its own source. Read endpoints follow the
existing PCF posture (in-cluster, report-only identity).

POST /ledger/events                 canonical evidence (pacs.002, camt entry, balance poll, generic)
POST /ledger/statements/swift       MT940 / MT942 / MT950 block-4 text
GET  /ledger/events                 by uetr / paymentId / correlationId / instructionId / externalReference
GET  /ledger/events/{id}/lineage    provenance chain for one event
GET  /ledger/truth                  LedgerTruthDecision for a subject
GET  /payments/{id}/ledger-truth    decision over stored events + PCF-collected evidence
POST /ledger/reconcile              reconciliation run (expected/actual/manual)
POST /nostro/positions/reconcile    nostro position reconciliation
GET  /ledger/sources                source registry (authority ceilings)
GET  /ledger/topics                 §13 event catalog + outbox status
POST /ledger/outbox/flush           deliver pending events (idempotent)
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

# Canonical payment-truth evidence classes (services/shared). PCF's own
# authority-level model decides WHAT is proven; this maps the proven
# authoritative state onto the shared EvidenceClass vocabulary so downstream
# consumers read one taxonomy. Observed-but-unauthoritative states are never
# labelled — a claim is not evidence.
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import payment_truth as _pt  # noqa: F401 - canonical contract presence
except ImportError:  # pragma: no cover - image without shared modules
    _pt = None

#: Authoritative lifecycle state -> canonical evidence classes it proves.
#: Only states gated by DESTINATION_CREDIT_EVIDENCE or better appear here;
#: SETTLED-family maps to rail_settlement, CREDITED-family to
#: beneficiary_credit, FINAL to the full chain. INTERNAL states
#: (RECONCILED without credit) map to nothing — reconciliation alone is not
#: beneficiary-credit evidence.
_AUTH_STATE_CLASSES: Dict[str, tuple] = {
    "POSTED": ("destination_posting",),
    "IN_CLEARING": ("rail_settlement",),
    "SETTLED": ("rail_settlement",),
    "CREDITED": ("beneficiary_credit",),
    "AVAILABLE": ("beneficiary_credit",),
    "FINAL": (
        "rail_settlement",
        "beneficiary_credit",
        "end_to_end",
    ),
}


def _canonical_evidence_classes(decision: "lt.LedgerTruthDecision") -> List[str]:
    """Canonical EvidenceClass labels for the AUTHORITATIVE state only.

    ``ObservedState`` may claim more than the evidence proves — labels are
    derived from ``authoritative_state``/``finality_state`` exclusively, so a
    rail finality or internal posting can never be reported as
    beneficiary credit."""
    out: List[str] = []
    for state in (
        decision.authoritative_state,
        "FINAL" if decision.finality_state.value == "FINAL" else "",
    ):
        for cls in _AUTH_STATE_CLASSES.get(state, ()):
            if cls not in out:
                out.append(cls)
    return out


from . import events as ev_mod
from . import ledger_live as ll
from . import ledger_recon as lr
from . import ledger_truth as lt
from . import nostro, source_factory
from . import truth_mesh as tm
from .durable_outbox import (
    DurableBalanceObservations,
    DurableLedgerInbox,
    DurableLedgerOutbox,
)
from .ledger_store_mssql import reader_from_env, writer_from_env
from .security import FleetAuthError, FleetSecurity
from .state_mssql import STATE

logger = logging.getLogger("pcf.ledger_live")

router = APIRouter(tags=["Ledger Live Bridge"])

REGISTRY = ll.SourceRegistry.load()
OUTBOX = DurableLedgerOutbox(STATE.store)
BALANCE_OBSERVATIONS = DurableBalanceObservations(STATE.store)
INBOX = DurableLedgerInbox(
    STATE.store,
    lambda events: _process_ingest(events),
    completion_processor=lambda work, result: _complete_reconciliation(work, result),
)
STORE = ll.LedgerEventStore(
    writer=writer_from_env(), reader=reader_from_env(OUTBOX.report_infrastructure_error)
)
SECURITY = FleetSecurity("payment-confirmation-fabric", "PCF")
_DECISIONS: Dict[str, lt.LedgerTruthDecision] = {}
DISCREPANCIES = tm.DiscrepancyRegister(writer=tm.writer_from_env())


def _escalate(discrepancies: List[tm.Discrepancy], correlation_id: str) -> List[str]:
    """Record and escalate each new discrepancy once; fail closed if durable write is unverified."""
    raised = []
    for d in discrepancies:
        try:
            new = DISCREPANCIES.record(d)
        except Exception:
            OUTBOX.report_infrastructure_error(
                "PCF_LEDGER_DISCREPANCY_PERSIST_FAILED", correlation_id
            )
            raise HTTPException(
                503,
                {
                    "error": "PCF_LEDGER_DISCREPANCY_PERSIST_FAILED",
                    "correlationId": correlation_id,
                    "message": "Discrepancy persistence could not be verified; reconcile before retry",
                },
            ) from None
        OUTBOX.enqueue(
            tm.ESCALATION_EVENT,
            {"discrepancy": d.as_dict()},
            idempotency_key=d.discrepancy_id,
            correlation_id=correlation_id,
        )
        if new:
            raised.append(d.discrepancy_id)
    return raised


def verified_principal(request: Request) -> str:
    try:
        claims = SECURITY.verify_request(request)
    except FleetAuthError as exc:
        raise HTTPException(
            exc.http_status, {"error": exc.code, "message": exc.message}
        )
    if not claims.get("verified"):
        if not SECURITY.jwt_public_key:
            raise HTTPException(
                503,
                {
                    "error": "JWT_KEY_NOT_PROVISIONED",
                    "message": "ledger ingest fails closed without a verification key",
                },
            )
        claims = SECURITY.jwt.verify(_bearer(request))  # raises → mapped below
    return str(claims.get("azp") or claims.get("sub"))


def _bearer(request: Request) -> Optional[str]:
    a = request.headers.get("authorization", "")
    return a[7:].strip() if a.lower().startswith("bearer ") else None


def _principal_dep(request: Request) -> str:
    try:
        return verified_principal(request)
    except FleetAuthError as exc:
        raise HTTPException(
            exc.http_status, {"error": exc.code, "message": exc.message}
        )


def _subject(e: ll.LedgerEvent) -> Optional[str]:
    for k in (
        "uetr",
        "payment_id",
        "correlation_id",
        "instruction_id",
        "external_reference",
    ):
        v = getattr(e, k)
        if v:
            return f"{k}:{v}"
    return None


def _related(subject_key: str) -> List[ll.LedgerEvent]:
    k, v = subject_key.split(":", 1)
    base = STORE.related(**{k: v})
    # widen by every key the base events carry (UETR ↔ PaymentId ↔ ExternalReference)
    keys: Dict[str, set] = {}
    for e in base:
        for kk, vv in e.keys().items():
            keys.setdefault(kk, set()).add(vv)
    out = {e.ledger_event_id: e for e in base}
    for kk, vals in keys.items():
        for vv in vals:
            for e in STORE.related(**{kk: vv}):
                out[e.ledger_event_id] = e
    return list(out.values())


def _decision_fingerprint(decision: lt.LedgerTruthDecision) -> str:
    """Version a projection by its material decision content.

    The evidence list order is an input/query artifact, not financial meaning;
    sort immutable evidence snapshots before hashing so the same evidence set
    produces one deterministic notification identity on retry.
    """
    material = decision.as_dict()
    material["EvidenceSet"] = sorted(material["EvidenceSet"], key=ll.canonical_json)
    return ll.sha256(ll.canonical_json(material))


def _publish_decision(
    subject_key: str,
    decision: lt.LedgerTruthDecision,
    supersession: List[str],
    events: Optional[List[ll.LedgerEvent]] = None,
) -> List[str]:
    emitted = []
    prev = _DECISIONS.get(subject_key)
    corr = subject_key.split(":", 1)[1]
    projection = _decision_fingerprint(decision)
    body = {
        "subject": subject_key,
        "decision": decision.as_dict(),
        "projectionRevision": projection,
    }
    # Beneficiary/account identity + finality vector state — populated only
    # from evidence actually held for this subject; omitted when unknown.
    accounts: List[str] = []
    for e in events or []:
        acct = getattr(e, "account_id", None)
        if acct and str(acct) not in accounts:
            accounts.append(str(acct))
    if len(accounts) == 1:
        body["accountId"] = accounts[0]
    elif accounts:
        # Multiple distinct accounts — report all, never pick one.
        body["accountIds"] = sorted(accounts)
    if decision.finality_state is not None:
        body["finalityState"] = decision.finality_state.value
    if prev is None or prev.authoritative_state != decision.authoritative_state:
        name = ev_mod.LIFECYCLE_EVENT.get(
            decision.current_state
        ) or ev_mod.LIFECYCLE_EVENT.get(decision.authoritative_state)
        if name:
            emitted.append(
                OUTBOX.enqueue(
                    name,
                    body,
                    idempotency_key=f"{subject_key}|{decision.authoritative_state}|{decision.current_state}|{projection}",
                    correlation_id=corr,
                )
            )
    if prev is None or prev.authority_level != decision.authority_level:
        emitted.append(
            OUTBOX.enqueue(
                "ledger.authority.changed",
                body,
                idempotency_key=f"{subject_key}|{decision.authority_level}|{projection}",
                correlation_id=corr,
            )
        )
    if prev is None or prev.finality_state != decision.finality_state:
        emitted.append(
            OUTBOX.enqueue(
                "ledger.finality.changed",
                body,
                idempotency_key=f"{subject_key}|{decision.finality_state.value}|{projection}",
                correlation_id=corr,
            )
        )
    if decision.conflicts:
        sig = ",".join(sorted(i for c in decision.conflicts for i in c.event_ids))
        emitted.append(
            OUTBOX.enqueue(
                "ledger.source.conflict",
                body,
                idempotency_key=f"{subject_key}|{sig}|{projection}",
                correlation_id=corr,
            )
        )
    _DECISIONS[subject_key] = decision
    return [e for e in emitted if e]


def _notification_failure(correlation_id: str) -> HTTPException:
    code = "PCF_LEDGER_NOTIFICATION_FAILED"
    OUTBOX.report_infrastructure_error(code, correlation_id)
    return HTTPException(
        503,
        {
            "error": code,
            "correlationId": correlation_id,
            "message": "Evidence is stored but notification persistence is unverified; retry the original evidence",
        },
    )


def _enqueue_ingested_event(e: ll.LedgerEvent, r: ll.IngestResult) -> None:
    corr = e.uetr or e.correlation_id or e.payment_id
    OUTBOX.enqueue(
        "ledger.entry.detected",
        {"event": e.to_dict()},
        idempotency_key=e.ledger_event_id,
        correlation_id=corr,
    )
    if (
        e.event_type == ll.LedgerEventType.ENTRY_POSTED.value
        and e.source_authority_level >= ll.AuthorityLevel.BANK_LEDGER_OBSERVATION
    ):
        OUTBOX.enqueue(
            "ledger.transaction.posted",
            {"event": e.to_dict()},
            idempotency_key=e.ledger_event_id,
            correlation_id=corr,
        )
    if r.balance_delta:
        OUTBOX.enqueue(
            "ledger.balance.changed",
            r.balance_delta,
            idempotency_key=e.ledger_event_id,
            correlation_id=corr,
        )


def _process_ingest(events: List[ll.LedgerEvent]) -> Dict[str, Any]:
    results, subjects, supersession = [], {}, {}
    for e in events:
        try:
            r = STORE.ingest(e)
        except Exception:
            correlation_id = e.correlation_id or str(uuid4())
            OUTBOX.report_infrastructure_error(
                "PCF_LEDGER_INGEST_FAILED", correlation_id
            )
            raise HTTPException(
                503,
                {
                    "error": "PCF_LEDGER_INGEST_FAILED",
                    "correlationId": correlation_id,
                    "message": "Ledger evidence persistence could not be verified; reconcile before retry",
                },
            ) from None
        item = {
            "ledgerEventId": e.ledger_event_id,
            "accepted": r.accepted,
            "duplicate": r.duplicate,
            "authority": ll.AuthorityLevel(e.source_authority_level).name,
            "claimedAuthority": ll.AuthorityLevel(e.claimed_authority_level).name,
            "authorityBasis": e.authority_basis,
        }
        results.append(item)
        if not r.accepted and not r.duplicate:
            continue
        e = r.event
        try:
            r.balance_delta = BALANCE_OBSERVATIONS.observe(e)
            _enqueue_ingested_event(e, r)
        except Exception:
            raise _notification_failure(
                e.correlation_id or e.uetr or e.payment_id or str(uuid4())
            ) from None
        sk = _subject(e)
        if sk:
            subjects[sk] = True
            if r.supersession_conflict:
                supersession.setdefault(sk, []).append(r.supersession_conflict)
    decisions, raised = {}, []
    for sk in subjects:
        related = _related(sk)
        d = lt.decide(
            related, {"key": sk}, supersession_conflicts=supersession.get(sk, [])
        )
        decisions[sk] = d.as_dict()
        try:
            _publish_decision(sk, d, supersession.get(sk, []), events=related)
        except Exception:
            raise _notification_failure(sk.split(":", 1)[1]) from None
        if d.conflicts:
            raised += _escalate(
                [
                    x
                    for x in tm.from_decision(d, sk)
                    if x.kind is tm.DiscrepancyKind.CONTRADICTION
                ],
                sk.split(":", 1)[1],
            )
    return {
        "results": results,
        "decisions": decisions,
        "persistence": STORE.persistence,
        "discrepanciesRaised": raised,
    }


def _ingest(events: List[ll.LedgerEvent]):
    if not events:
        return {
            "results": [],
            "decisions": {},
            "persistence": STORE.persistence,
            "discrepanciesRaised": [],
        }
    try:
        completed, result = INBOX.accept(events)
    except Exception:
        correlation_id = events[0].correlation_id or events[0].uetr or str(uuid4())
        OUTBOX.report_infrastructure_error("PCF_LEDGER_INBOX_FAILED", correlation_id)
        raise HTTPException(
            503,
            {
                "error": "PCF_LEDGER_INBOX_FAILED",
                "correlationId": correlation_id,
                "message": "Evidence inbox persistence or processing could not be verified",
            },
        ) from None
    return result if completed else JSONResponse(status_code=202, content=result)


def _build(body: Dict[str, Any], principal: str) -> List[ll.LedgerEvent]:
    kind = str(body.get("kind") or "").lower()
    payload = body.get("payload") or {}
    ctx = {
        k: body[k]
        for k in (
            "institution_id",
            "tenant_id",
            "kore_id",
            "source_node",
            "source_agent",
            "source_jurisdiction",
            "payment_id",
            "correlation_id",
            "settlement_id",
        )
        if body.get(k)
    }
    raw_ref = body.get("rawPayloadReference")
    if kind == "pacs002":
        return [
            ll.from_pacs002(
                payload,
                source_id=principal,
                registry=REGISTRY,
                raw_payload_reference=raw_ref,
                **ctx,
            )
        ]
    if kind in ("camt.052", "camt.053", "camt.054"):
        entries = payload if isinstance(payload, list) else [payload]
        return [
            ll.from_camt_entry(
                en,
                message=kind,
                source_id=principal,
                registry=REGISTRY,
                raw_payload_reference=raw_ref,
                **ctx,
            )
            for en in entries
        ]
    if kind == "balance":
        return [
            ll.from_balance_poll(
                payload,
                source_id=principal,
                registry=REGISTRY,
                raw_payload_reference=raw_ref,
                **ctx,
            )
        ]
    if kind == "generic":
        evt = ll.EvidenceType(body["evidenceType"])
        if evt in ll.INTERNAL_ONLY_TYPES:
            raise HTTPException(
                422, f"{evt.value} cannot be ingested — minted only by reconciliation"
            )
        attrs = {
            k: v
            for k, v in (body.get("attributes") or {}).items()
            if k in {f for f in ll.LedgerEvent.__dataclass_fields__}
        }
        attrs.update(ctx)
        return [
            ll.build_event(
                evidence_type=evt,
                event_type=ll.LedgerEventType(body["eventType"]),
                payload=payload,
                source_system=str(body.get("sourceSystem") or principal),
                source_id=principal,
                registry=REGISTRY,
                claimed_authority=(
                    ll.AuthorityLevel[body["claimedAuthority"]]
                    if body.get("claimedAuthority")
                    else None
                ),
                ledger_type=ll.LedgerType(body.get("ledgerType", "BANK_CORE")),
                raw_payload_reference=raw_ref,
                signature=body.get("signature"),
                **attrs,
            )
        ]
    raise HTTPException(
        422,
        "kind must be one of pacs002, camt.052, camt.053, camt.054, balance, generic",
    )


@router.post("/ledger/events")
def ingest_events(
    body: Dict[str, Any] = Body(...), principal: str = Depends(_principal_dep)
):
    try:
        events = _build(body, principal)
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, f"invalid evidence: {exc}") from exc
    return _ingest(events)


@router.post("/ledger/statements/swift")
def ingest_swift(
    body: Dict[str, Any] = Body(...), principal: str = Depends(_principal_dep)
):
    try:
        events = ll.from_swift_statement(
            str(body["text"]),
            str(body["mtType"]),
            source_id=principal,
            registry=REGISTRY,
            **{k: body[k] for k in ("institution_id", "tenant_id") if body.get(k)},
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, f"invalid statement: {exc}") from exc
    return _ingest(events)


@router.get("/ledger/events")
def list_events(
    uetr: Optional[str] = None,
    paymentId: Optional[str] = None,
    correlationId: Optional[str] = None,
    instructionId: Optional[str] = None,
    externalReference: Optional[str] = None,
):
    evs = STORE.related(
        uetr=uetr,
        payment_id=paymentId,
        correlation_id=correlationId,
        instruction_id=instructionId,
        external_reference=externalReference,
    )
    return {"count": len(evs), "events": [e.to_dict() for e in evs]}


@router.get("/ledger/events/{event_id}/lineage")
def event_lineage(event_id: str):
    e = STORE.get(event_id)
    if not e:
        raise HTTPException(404, "ledger event not found")
    return ll.lineage(e, REGISTRY)


@router.get("/ledger/truth")
def ledger_truth(
    uetr: Optional[str] = None,
    paymentId: Optional[str] = None,
    correlationId: Optional[str] = None,
):
    key = (
        f"uetr:{uetr}"
        if uetr
        else (
            f"payment_id:{paymentId}"
            if paymentId
            else f"correlation_id:{correlationId}" if correlationId else None
        )
    )
    if not key:
        raise HTTPException(422, "uetr, paymentId or correlationId required")
    decision = lt.decide(_related(key), {"key": key})
    out = decision.as_dict()
    out["canonicalEvidenceClasses"] = _canonical_evidence_classes(decision)
    return out


@router.get("/payments/{payment_id}/ledger-truth")
def payment_ledger_truth(payment_id: str):
    try:
        payment, ev = source_factory.collect(payment_id)
    except Exception as exc:
        payment, ev = {}, {}
        logger.warning("evidence source unavailable for %s: %s", payment_id, exc)
    estate = ll.from_pcf_evidence(payment or {}, ev or {}, REGISTRY)
    uetr = str((payment or {}).get("uetr") or "") or None
    stored = _related(f"uetr:{uetr}") if uetr else _related(f"payment_id:{payment_id}")
    decision = lt.decide(estate + stored, {"paymentId": payment_id, "uetr": uetr or ""})
    out = decision.as_dict()
    out["finalityPermitted"] = lt.finality_permitted(decision)
    out["estateEvidenceSource"] = "AVAILABLE" if payment else "UNAVAILABLE"
    out["canonicalEvidenceClasses"] = _canonical_evidence_classes(decision)
    return out


def _complete_reconciliation(work, ingest):
    run_id = work["run"]["runId"]
    for notification in work["notifications"]:
        OUTBOX.enqueue(
            notification["eventName"],
            notification["body"],
            idempotency_key=notification["idempotencyKey"],
            correlation_id=run_id,
        )
    found = [
        tm.Discrepancy(
            item["discrepancyId"],
            tm.DiscrepancyKind(item["kind"]),
            tm.Severity(item["severity"]),
            item["subject"],
            item["source"],
            tuple(item["references"]),
            item.get("detail", ""),
        )
        for item in work["discrepancies"]
    ]
    result = dict(work["run"])
    result["decisions"] = ingest["decisions"]
    result["discrepancies"] = work["discrepancies"]
    result["discrepanciesRaised"] = _escalate(found, run_id) + ingest.get(
        "discrepanciesRaised", []
    )
    return result


@router.post("/ledger/reconcile")
def reconcile(
    body: Dict[str, Any] = Body(...), principal: str = Depends(_principal_dep)
):
    tenant = INBOX.tenant_id
    try:
        expected = [lr.ReconItem.from_mapping(m) for m in body.get("expected", [])]
        actual = [lr.ReconItem.from_mapping(m) for m in body.get("actual", [])]
        for item in actual:
            item.authority_level = int(ll.AuthorityLevel.KORENET_INTENT)
        for eid in body.get("actualLedgerEventIds", []):
            event = STORE.get(eid)
            if event is None or event.tenant_id != tenant:
                raise HTTPException(409, "Referenced ledger evidence is unavailable")
            actual.append(lr.ReconItem.from_ledger_event(event))
        manual_matches = [
            dict(item, actor=principal) for item in body.get("manualMatches", [])
        ]
        run = lr.ReconciliationEngine(
            lr.ReconPolicy.from_mapping(body.get("policy"))
        ).run(expected, actual, manual_matches)
    except (ValueError, KeyError, ArithmeticError) as exc:
        raise HTTPException(422, f"invalid reconciliation input: {exc}") from exc
    run.run_id = f"RR-{ll.sha256(ll.canonical_json({'tenant': tenant, 'inputHash': run.input_hash}))[:24]}"
    minted = lr.reconciled_events(
        run, {e.item_id: e for e in expected}, {a.item_id: a for a in actual}, REGISTRY
    )
    for event in minted:
        event.tenant_id = tenant
    summary = run.summary()
    summary["reconciledFinalEventsMinted"] = len(minted)
    notifications = [
        {
            "eventName": (
                "ledger.reconciliation.completed"
                if run.status == "COMPLETED"
                else "ledger.reconciliation.failed"
            ),
            "body": {key: value for key, value in summary.items() if key != "results"},
            "idempotencyKey": run.run_id,
        }
    ]
    for outcome, results in (("matched", run.matched), ("unmatched", run.unmatched)):
        for match in results:
            notifications.append(
                {
                    "eventName": f"ledger.payment.{outcome}",
                    "body": match.as_dict(),
                    "idempotencyKey": f"{run.run_id}|{','.join(sorted(match.expected_ids))}|{','.join(sorted(match.actual_ids))}",
                }
            )
    work = {
        "kind": "RECONCILIATION",
        "tenantId": tenant,
        "run": summary,
        "notifications": notifications,
        "discrepancies": [item.as_dict() for item in tm.assess(run)],
    }
    try:
        completed, result = INBOX.accept(minted, work=work)
    except Exception:
        OUTBOX.report_infrastructure_error(
            "PCF_RECONCILIATION_INBOX_FAILED", run.run_id
        )
        raise HTTPException(
            503,
            {"error": "PCF_RECONCILIATION_INBOX_FAILED", "correlationId": run.run_id},
        ) from None
    return result if completed else JSONResponse(status_code=202, content=result)


@router.get("/ledger/discrepancies")
def list_discrepancies(status: Optional[str] = None):
    return {
        "persistence": DISCREPANCIES.persistence,
        "discrepancies": DISCREPANCIES.list(status=status),
    }


@router.post("/ledger/discrepancies/{discrepancy_id}/resolve")
def resolve_discrepancy(
    discrepancy_id: str,
    body: Dict[str, Any] = Body(...),
    principal: str = Depends(_principal_dep),
):
    try:
        res = DISCREPANCIES.resolve(
            discrepancy_id,
            actor=principal,
            reason=str(body.get("reason") or ""),
            evidence_reference=str(body.get("evidenceReference") or ""),
        )
    except KeyError:
        raise HTTPException(404, "unknown discrepancy") from None
    except tm.ResolutionRejected as exc:
        raise HTTPException(409, str(exc)) from None
    return res.as_dict()


@router.post("/nostro/positions/reconcile")
def nostro_position(body: Dict[str, Any] = Body(...)):
    try:
        e = body["expected"]
        exp = nostro.position_from_entries(
            e["accountId"],
            e["currency"],
            "KORENET_EXPECTED",
            e.get("opening", "0"),
            e.get("entries", []),
            reserved=e.get("reserved", "0"),
        )
        rep = None
        if body.get("reported"):
            r = body["reported"]
            rep = nostro.position_from_entries(
                r["accountId"],
                r["currency"],
                "BANK_REPORTED",
                r.get("opening", "0"),
                r.get("entries", []),
                closing=r.get("closing"),
                intraday=r.get("intraday"),
                available=r.get("available"),
                authority_level=int(r.get("authorityLevel", 0)),
            )
    except (KeyError, ValueError, ArithmeticError) as exc:
        raise HTTPException(422, f"invalid nostro input: {exc}") from exc
    out = nostro.reconcile_position(
        exp,
        rep,
        body.get("materiality", "0.01"),
        unmatched_expected=int(body.get("unmatchedExpected", 0)),
        unmatched_reported=int(body.get("unmatchedReported", 0)),
    )
    if out["break"]:
        OUTBOX.enqueue(
            "ledger.nostro.break",
            out,
            idempotency_key=f"{exp.account_id}|{out['difference']}|{body.get('asOf', '')}",
            correlation_id=exp.account_id,
        )
    return out


@router.get("/ledger/sources")
def ledger_sources():
    return REGISTRY.summary()


@router.get("/ledger/topics")
def ledger_topics():
    return {
        "events": list(ev_mod.LEDGER_LIVE_EVENTS),
        "topics": ev_mod.LEDGER_TOPICS,
        "outbox": OUTBOX.stats(),
    }


@router.post("/ledger/outbox/flush")
def flush_outbox(principal: str = Depends(_principal_dep)):
    return OUTBOX.flush()


def health() -> Dict[str, Any]:
    return {
        "store": STORE.stats(),
        "sources": {
            "registered": REGISTRY.summary()["registeredSources"],
            "configHash": REGISTRY.config_hash,
        },
        "outbox": OUTBOX.stats(),
        "inbox": INBOX.stats(),
        "ingestAuth": (
            "VERIFIED_JWT_REQUIRED"
            if SECURITY.jwt_public_key
            else "DISABLED_FAIL_CLOSED"
        ),
    }

"""Payment Confirmation Fabric — read-only HTTP surface.

GET /health
GET /payments/{id}/confirmation        full dimensioned report (spec §74)
GET /payments/{id}/source-proof        source dimension only
GET /payments/{id}/nostro              nostro dimension only
GET /payments/{id}/destination-proof   destination + beneficiary dims
GET /payments/{id}/reconciliation      reconciliation dimension + breaks
GET /payments/{id}/evidence            raw evidence refs

Shadow-mode: read-only DB access, no writes, no financial authority.
Errors route to EventBus/Teams via the estate alert path when configured;
locally they return honest 5xx/UNKNOWN — never a fabricated confirmation.
"""

from __future__ import annotations

import os
from dataclasses import asdict
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from . import dataestate, engine, ledger_api, nostro, source_factory, watch
from .convergence import evaluate_convergence
from .finality_vector import build_finality_vector
from .profiles import profile_for_payment
from .state_mssql import STATE as OPERATIONAL_STATE

app = FastAPI(title="KoreNet Payment Confirmation Fabric", version="1.3.0")
app.include_router(ledger_api.router)


@app.on_event("startup")
def _start_watch():
    try:
        configured = (
            source_factory.has_dsn()
            and ledger_api.STORE.persistence == "MSSQL"
            and ledger_api.STORE.durable_reader_configured
        )
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_DURABLE_SQL_CONFIGURATION_INVALID", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires valid durable SQL configuration before startup"
        ) from None
    if not configured:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_DURABLE_SQL_REQUIRED", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires SQL evidence storage and a dedicated SQL ledger writer before startup"
        )
    try:
        OPERATIONAL_STATE.store().assert_ready()
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_STORAGE_UNAVAILABLE", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires reachable operational SQL storage with the expected schema before startup"
        ) from None
    watch.start()


def _report(payment_id: str):
    try:
        payment, ev = source_factory.collect(payment_id)
    except Exception as exc:
        raise HTTPException(503, f"evidence source unavailable: {exc}") from exc
    return engine.evaluate(payment, ev)


def _dim(rep, *names):
    return {
        n: {
            "state": rep.dimensions[n].state,
            "evidence": [vars(e) for e in rep.dimensions[n].evidence],
            "exceptions": rep.dimensions[n].exceptions,
        }
        for n in names
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "payment-confirmation-fabric",
        "version": app.version,
        "ledgerLive": ledger_api.health(),
    }


@app.get("/readyz")
def readiness():
    ledger_health = ledger_api.health()
    storage = {
        "declarationsAligned": False,
        "runtimeVerified": False,
        "blockers": [{"reason": "STORAGE_CONFIGURATION_UNAVAILABLE"}],
    }
    try:
        storage = dataestate.ProductionDataAuthorityRegistry.load().storage_readiness()
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STORAGE_CONFIGURATION_INVALID", str(uuid4())
        )
    try:
        database_configured = source_factory.has_dsn()
    except RuntimeError:
        database_configured = False
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_SQL_CONFIGURATION_INVALID", str(uuid4())
        )
    checks = {
        "evidenceDatabaseConfigured": database_configured,
        "durableLedgerStoreConfigured": ledger_health["store"]["persistence"]
        == "MSSQL",
        "durableLedgerReaderConfigured": ledger_health["store"].get("readThrough")
        is True,
        "ledgerSourcesRegistered": ledger_health["sources"]["registered"] > 0,
        "ingestAuthenticationConfigured": ledger_health["ingestAuth"]
        == "VERIFIED_JWT_REQUIRED",
        "eventTransportConfigured": ledger_health["outbox"]["transport"]
        == "SERVICE_BUS",
        "storageDeclarationsAligned": storage["declarationsAligned"],
        "durableOperationalStateReady": False,
        "evidenceDatabaseReachable": False,
        "evidenceSchemaReadable": False,
    }
    if checks["durableLedgerStoreConfigured"]:
        try:
            OPERATIONAL_STATE.store().assert_ready()
            checks["durableOperationalStateReady"] = True
        except Exception:
            ledger_api.OUTBOX.report_infrastructure_error(
                "PCF_STATE_STORAGE_UNAVAILABLE", str(uuid4())
            )
    if all(
        value
        for name, value in checks.items()
        if name
        not in (
            "evidenceDatabaseReachable",
            "evidenceSchemaReadable",
            "storageDeclarationsAligned",
            "durableOperationalStateReady",
        )
    ):
        try:
            connection = source_factory.connect(
                timeout_s=int(os.environ.get("PCF_SQL_READYZ_TIMEOUT_S", "45"))
            )
            try:
                checks["evidenceDatabaseReachable"] = (
                    connection.cursor().execute("SELECT 1").fetchone()[0] == 1
                )
                if checks["evidenceDatabaseReachable"]:
                    source_factory.adapter().check_read_schema(connection)
                    checks["evidenceSchemaReadable"] = True
            finally:
                connection.close()
        except Exception:
            checks["evidenceSchemaReadable"] = False
            ledger_api.OUTBOX.report_infrastructure_error(
                "PCF_SQL_READINESS_FAILED", str(uuid4())
            )
    ready = all(checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "service": "payment-confirmation-fabric",
            "checks": checks,
            "storage": storage,
        },
    )


def _convergence(payment_id: str):
    try:
        payment, ev = source_factory.collect(payment_id)
    except Exception as exc:
        raise HTTPException(503, f"evidence source unavailable: {exc}") from exc
    if not payment:
        raise HTTPException(404, "payment not found")
    return evaluate_convergence(
        payment, ev, profile_for_payment(payment), engine.evaluate(payment, ev)
    )


@app.get("/payments/{payment_id}/convergence")
def convergence(payment_id: str):
    return _convergence(payment_id).as_dict()


@app.get("/payments/{payment_id}/finality-vector")
def finality_vector(payment_id: str):
    return build_finality_vector(_convergence(payment_id)).as_dict()


@app.get("/payments/{payment_id}/twin")
def twin(payment_id: str):
    from .service import persist_transaction_twin
    from .state_mssql import STATE as operational_state

    correlation_id = str(uuid4())

    def collect(payment_key: str):
        try:
            payment, evidence = source_factory.collect(payment_key)
        except Exception:
            ledger_api.OUTBOX.report_infrastructure_error(
                "PCF_TWIN_SOURCE_UNAVAILABLE", correlation_id
            )
            raise HTTPException(503, "Evidence source unavailable") from None
        if not payment:
            raise HTTPException(404, "payment not found")
        return payment, evidence

    try:
        current = persist_transaction_twin(
            payment_id, correlation_id, collect=collect, state=operational_state
        )
    except HTTPException:
        raise
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_TWIN_PERSISTENCE_UNAVAILABLE", correlation_id
        )
        raise HTTPException(503, "Operational twin persistence unavailable") from None
    return current.as_dict()


@app.get("/watch/status")
def watch_status():
    return watch.status()


@app.get("/payments/{payment_id}/confirmation")
def confirmation(payment_id: str):
    r = _report(payment_id)
    if not r.dimensions or (r.overall_state == "UNKNOWN" and not r.uetr):
        raise HTTPException(404, "payment not found")
    return {
        "paymentId": r.payment_id,
        "uetr": r.uetr,
        "koreId": r.kore_id,
        "sourceState": r.source_state,
        "nostroState": r.nostro_state,
        "settlementState": r.settlement_state,
        "destinationState": r.destination_state,
        "beneficiaryState": r.beneficiary_state,
        "reconciliationState": r.reconciliation_state,
        "overallState": r.overall_state,
        "evidenceIds": r.evidence_ids,
        "exceptions": r.exceptions,
        "dimensions": _dim(
            r,
            "source",
            "nostro",
            "settlement",
            "destination",
            "beneficiary",
            "reconciliation",
        ),
    }


@app.get("/payments/{payment_id}/source-proof")
def source_proof(payment_id: str):
    return _dim(_report(payment_id), "source")


@app.get("/payments/{payment_id}/nostro")
def nostro_dim(payment_id: str):
    return _dim(_report(payment_id), "nostro")


@app.get("/payments/{payment_id}/nostro-expectation")
def nostro_expectation(payment_id: str):
    """Expected nostro movement + deterministic match result (§23/§25)."""
    try:
        payment, ev = source_factory.collect(payment_id)
    except Exception as exc:
        raise HTTPException(503, f"evidence source unavailable: {exc}") from exc
    exp = nostro.expectation(payment or {})
    if not exp:
        raise HTTPException(404, "no trackable expectation (missing UETR/payment)")
    entries = ev.get("statement_entries", [])
    state, hit = nostro.match(exp, entries)
    dexp = nostro.destination_expectation(payment or {})
    return {
        "expectation": asdict(exp),
        "matchState": state.value,
        "matchedEntry": hit,
        "observedEntries": len(entries),
        "destinationExpectation": asdict(dexp) if dexp else None,
    }


@app.get("/nostro/expectations")
def nostro_expectations(window_h: int = 72, limit: int = 500):
    """Fleet view: expected vs observed nostro movement for all open payments."""
    if not source_factory.has_dsn():
        raise HTTPException(503, "no evidence connection string — fail closed")
    src = source_factory.adapter()
    try:
        conn = source_factory.connect(timeout_s=30)
    except Exception as exc:
        raise HTTPException(503, f"evidence source unavailable: {exc}") from exc
    try:
        payments = src.open_payments(conn, window_h, min(limit, 1000))
        entries = src.recent_statement_entries(conn)
    finally:
        conn.close()
    from datetime import date

    today = date.today().isoformat()
    out = []
    for p in payments:
        exp = nostro.expectation(p)
        if not exp:
            continue
        state, _ = nostro.match(exp, entries)
        overdue = (
            state == nostro.MatchState.UNMATCHED_EXPECTED
            and bool(exp.value_date_expected)
            and exp.value_date_expected < today
        )
        out.append(
            {
                "koreId": p.get("kore_id"),
                "uetr": str(p.get("uetr") or ""),
                "expectation": asdict(exp),
                "matchState": state.value,
                "overdue": overdue,
            }
        )
    counts = {}
    overdue_n = 0
    for o in out:
        counts[o["matchState"]] = counts.get(o["matchState"], 0) + 1
        overdue_n += 1 if o["overdue"] else 0
    return {
        "payments": len(out),
        "observedEntries": len(entries),
        "overdueExpectations": overdue_n,
        "matchStateCounts": counts,
        "expectations": out,
    }


@app.get("/payments/{payment_id}/destination-proof")
def destination_proof(payment_id: str):
    return _dim(_report(payment_id), "destination", "beneficiary")


@app.get("/payments/{payment_id}/reconciliation")
def reconciliation(payment_id: str):
    return _dim(_report(payment_id), "reconciliation")


@app.get("/payments/{payment_id}/evidence")
def evidence(payment_id: str):
    r = _report(payment_id)
    return {
        "paymentId": r.payment_id,
        "evidenceIds": r.evidence_ids,
        "dimensions": _dim(r, *r.dimensions.keys()),
    }

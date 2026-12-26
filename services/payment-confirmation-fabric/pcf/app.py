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

import logging
import os
import threading
from dataclasses import asdict
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from . import dataestate, engine, ledger_api, nostro, source_factory, watch
from .convergence import evaluate_convergence
from .finality_vector import build_finality_vector
from .payment_response import COVERAGE_DOMAIN, INCIDENT_DOMAIN, analyze_payment_response
from .profiles import profile_for_payment
from .state_mssql import STATE as OPERATIONAL_STATE

logger = logging.getLogger("pcf.app")

app = FastAPI(title="KoreNet Payment Confirmation Fabric", version="1.4.0")
app.include_router(ledger_api.router)


class _PersistentSqlProbe:
    """Thread-safe, long-lived SQL connection used only for readiness probes.

    Azure SQL logins from the eastus cluster to korenet-sql-san-prod are
    intermittent and can take tens of seconds even though an established
    connection answers schema probes in milliseconds.  Opening fresh writer
    and reader connections inside every ten-second Kubernetes probe made that
    transient login behaviour a readiness outage.  This probe keeps the
    established connections warm, serializes access because pyodbc connections
    are not thread-safe, and discards/reopens a connection after any error.
    It is never used for evidence reads or state writes.
    """

    def __init__(self, connect):
        self._connect = connect
        self._connection = None
        self._lock = threading.Lock()

    def _discard_unlocked(self) -> None:
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass

    def reset(self) -> None:
        with self._lock:
            self._discard_unlocked()

    def run(self, check):
        with self._lock:
            if self._connection is None:
                self._connection = self._connect()
            try:
                return check(self._connection)
            except Exception:
                self._discard_unlocked()
                raise


def _evidence_probe_connect():
    return source_factory.connect(
        timeout_s=int(os.environ.get("PCF_SQL_READYZ_TIMEOUT_S", "8"))
    )


_EVIDENCE_SQL_PROBE = _PersistentSqlProbe(_evidence_probe_connect)
_OPERATIONAL_SQL_PROBE = None
_OPERATIONAL_SQL_PROBE_STORE = None


def _check_evidence_probe(connection, outcome=None) -> None:
    cursor = connection.cursor()
    try:
        if cursor.execute("SELECT 1").fetchone()[0] != 1:
            raise RuntimeError("PCF SQL evidence connectivity probe failed")
        if outcome is not None:
            outcome["reachable"] = True
    finally:
        cursor.close()
    source_factory.adapter().check_read_schema(connection)
    # pyodbc connections default to manual transaction mode.  End the
    # read-only probe transaction so the warm connection never holds locks.
    connection.rollback()


def _operational_probe():
    global _OPERATIONAL_SQL_PROBE, _OPERATIONAL_SQL_PROBE_STORE
    store = OPERATIONAL_STATE.store()
    if _OPERATIONAL_SQL_PROBE is None or _OPERATIONAL_SQL_PROBE_STORE is not store:
        if _OPERATIONAL_SQL_PROBE is not None:
            _OPERATIONAL_SQL_PROBE.reset()
        _OPERATIONAL_SQL_PROBE = _PersistentSqlProbe(store.connect)
        _OPERATIONAL_SQL_PROBE_STORE = store
    return store, _OPERATIONAL_SQL_PROBE


def _check_operational_probe(store, connection) -> None:
    store.check_ready(connection)
    # State operations use manual transactions; this probe is read-only and
    # must leave no transaction open on its warm connection.
    connection.rollback()


def _reset_sql_probes() -> None:
    """Test and shutdown hook: close warm probe connections without touching traffic connections."""
    _EVIDENCE_SQL_PROBE.reset()
    if _OPERATIONAL_SQL_PROBE is not None:
        _OPERATIONAL_SQL_PROBE.reset()


def _verify_sql_evidence_store() -> None:
    """Live-verify every SQL side of the durable evidence path.

    This is intentionally more than configuration validation: the read-only
    evidence schema, ledger writer and ledger reader each prove connectivity,
    database identity and schema shape.  No evidence row is read or written.
    """
    # This validates and warms the same persistent probe connection used by
    # /readyz.  The factory applies the bounded source_factory login-retry
    # policy while the resulting established connection stays warm.
    _EVIDENCE_SQL_PROBE.run(_check_evidence_probe)
    ledger_api.STORE.assert_durable_ready()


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
        _verify_sql_evidence_store()
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_SQL_EVIDENCE_STORE_UNAVAILABLE", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires a reachable SQL evidence store with the expected schema before startup"
        ) from None
    message = "PCF evidence store SQL connected: read schema, ledger writer and ledger reader verified"
    logger.info(message)
    # uvicorn does not attach handlers to application-specific loggers in the
    # distroless production image; stdout is the operational startup record.
    print(message, flush=True)
    try:
        operational_store, operational_probe = _operational_probe()
        operational_probe.run(
            lambda connection: _check_operational_probe(operational_store, connection)
        )
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_STORAGE_UNAVAILABLE", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires reachable operational SQL storage with the expected schema before startup"
        ) from None
    try:
        ledger_api.OUTBOX.assert_durable_ready()
        ledger_api.OUTBOX.start()
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_OUTBOX_STORAGE_UNAVAILABLE", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires a verified durable outbox before startup"
        ) from None
    try:
        ledger_api.INBOX.assert_durable_ready()
        ledger_api.INBOX.start()
    except Exception:
        ledger_api.INBOX.stop()
        ledger_api.OUTBOX.stop()
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_INBOX_STORAGE_UNAVAILABLE", str(uuid4())
        )
        raise RuntimeError(
            "PCF requires a verified durable inbox before startup"
        ) from None
    try:
        watch.start()
    except Exception:
        ledger_api.INBOX.stop()
        ledger_api.OUTBOX.stop()
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_WATCH_START_FAILED", str(uuid4())
        )
        raise RuntimeError("PCF watch failed to start") from None


@app.on_event("shutdown")
def _stop_outbox():
    ledger_api.INBOX.stop()
    ledger_api.OUTBOX.stop()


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


# Compatibility aliases for callers and monitors configured against the
# repo-standard .NET probe surface.  They intentionally invoke the same
# implementations rather than reporting a second, weaker health state.
app.get("/healthz")(health)
app.get("/health/live")(health)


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
            operational_store, operational_probe = _operational_probe()
            operational_probe.run(
                lambda connection: _check_operational_probe(
                    operational_store, connection
                )
            )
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
        evidence_outcome = {"reachable": False}
        try:
            _EVIDENCE_SQL_PROBE.run(
                lambda connection: _check_evidence_probe(connection, evidence_outcome)
            )
            checks["evidenceDatabaseReachable"] = True
            checks["evidenceSchemaReadable"] = True
        except Exception:
            checks["evidenceDatabaseReachable"] = evidence_outcome["reachable"]
            checks["evidenceSchemaReadable"] = False
            ledger_api.OUTBOX.report_infrastructure_error(
                "PCF_SQL_READINESS_FAILED", str(uuid4())
            )
    # Estate-authority migration state is reported verbatim for operators, but
    # it is not a container-readiness dependency of this bridge.  Some domains
    # in that registry belong to other services (for example KSSCP), while the
    # state stores this process actually uses are probed directly above.
    # Treating the estate-wide declaration file as a hard pod gate made the
    # ledger bridge permanently unavailable even when every dependency it
    # serves from was configured, reachable and schema-verified.
    ready = all(
        value for name, value in checks.items() if name != "storageDeclarationsAligned"
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "service": "payment-confirmation-fabric",
            "checks": checks,
            "storage": storage,
        },
    )


app.get("/health/ready")(readiness)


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


def _operational_store_or_503():
    correlation_id = str(uuid4())
    try:
        return OPERATIONAL_STATE.store()
    except Exception:
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_STORAGE_UNAVAILABLE", correlation_id
        )
        raise HTTPException(
            503,
            {
                "error": "PCF_STATE_STORAGE_UNAVAILABLE",
                "correlationId": correlation_id,
            },
        ) from None


def _find_state_record(domain: str, payment_key: str):
    """Load by deterministic key, then by payment aliases.

    Coverage entries key on UETR when present; callers may use KoreNet payment
    id. The fallback scan only reads existing matrix/incident metadata and
    returns the first exact alias match — never a fuzzy payment lookup.
    """
    store = _operational_store_or_503()
    direct = store.load(domain, payment_key)
    if direct:
        return payment_key, direct[0], direct[1]
    try:
        for record_id, version, payload in store.record_items(domain):
            aliases = {
                str(payload.get("paymentKey") or ""),
                str(payload.get("paymentId") or ""),
                str(payload.get("uetr") or ""),
                str(payload.get("koreId") or ""),
            }
            incident = payload.get("incident") or {}
            aliases.update(
                {
                    str(incident.get("paymentKey") or ""),
                    str(incident.get("paymentId") or ""),
                    str(incident.get("uetr") or ""),
                }
            )
            if payment_key in aliases:
                return record_id, version, payload
    except Exception:
        correlation_id = str(uuid4())
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_READ_FAILED", correlation_id
        )
        raise HTTPException(
            503,
            {"error": "PCF_STATE_READ_FAILED", "correlationId": correlation_id},
        ) from None
    return None


@app.get("/coverage-matrix")
def coverage_matrix():
    """v1.4 per-payment coverage matrix entries.

    Entries are retained after release; ``coverageRequired`` is the release
    predicate (authenticated provider outcome or assigned exception), never
    deletion of the payment from the matrix.
    """
    store = _operational_store_or_503()
    try:
        rows = store.record_items(COVERAGE_DOMAIN)
    except Exception:
        correlation_id = str(uuid4())
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_READ_FAILED", correlation_id
        )
        raise HTTPException(
            503,
            {"error": "PCF_STATE_READ_FAILED", "correlationId": correlation_id},
        ) from None
    return {
        "schemaVersion": "usetl-failed-response-v1.4",
        "count": len(rows),
        "entries": [
            dict(payload, stateVersion=version, recordId=record_id)
            for record_id, version, payload in rows
        ],
    }


@app.get("/payments/{payment_id}/coverage-matrix")
def payment_coverage_matrix(payment_id: str):
    found = _find_state_record(COVERAGE_DOMAIN, payment_id)
    if not found:
        raise HTTPException(404, "coverage matrix entry not found")
    record_id, version, payload = found
    return dict(payload, stateVersion=version, recordId=record_id)


@app.get("/payments/{payment_id}/response-incidents")
def payment_response_incidents(payment_id: str):
    store = _operational_store_or_503()
    try:
        rows = store.record_items(INCIDENT_DOMAIN)
    except Exception:
        correlation_id = str(uuid4())
        ledger_api.OUTBOX.report_infrastructure_error(
            "PCF_STATE_READ_FAILED", correlation_id
        )
        raise HTTPException(
            503,
            {"error": "PCF_STATE_READ_FAILED", "correlationId": correlation_id},
        ) from None
    matches = []
    for record_id, version, payload in rows:
        incident = payload.get("incident") or {}
        aliases = {
            str(payload.get("paymentKey") or ""),
            str(incident.get("paymentKey") or ""),
            str(incident.get("paymentId") or ""),
            str(incident.get("uetr") or ""),
        }
        if payment_id in aliases:
            matches.append(dict(payload, stateVersion=version, recordId=record_id))
    return {"count": len(matches), "incidents": matches}


@app.get("/payments/{payment_id}/response-analysis")
def payment_response_analysis(payment_id: str):
    """On-demand v1.4 classification against currently collected evidence."""
    try:
        payment, ev = source_factory.collect(payment_id)
    except Exception as exc:
        raise HTTPException(503, f"evidence source unavailable: {exc}") from exc
    if not payment:
        raise HTTPException(404, "payment not found")
    return analyze_payment_response(
        payment, ev, profile=profile_for_payment(payment)
    ).as_dict()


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

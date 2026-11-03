"""Golden Age System (G.A.S.) — FastAPI surface.

Receipt ingest, evidence-chain evaluation, genesis lifecycle, certification
gates, desired-state reconciliation, capability register, audit surface.

Auth posture: when ``GAS_AUTH_ENFORCE=true`` mutating endpoints require a
Bearer JWT verified against the fleet key. Without an enforced mode the
service runs read-mostly and receipt ingest still requires a valid LICK
receipt signature — signature-less receipts can never enter the chain.
"""

from __future__ import annotations

import hashlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from .capabilities import capability_register
from .config import GasConfig
from .desired_state import desired_manifest, drift_report, observed_state
from .events import OutboxDispatcher, ServiceBusPublisher
from .gates import GATE_IDS, certification_manifest, evaluate_gates
from .genesis import GenesisLifecycle, STATES
from .lick import resolve_key
from .receipts import ReceiptPipeline, ReceiptRejected
from .store import SqlServerStore, VolatileStore

SERVICE_VERSION = "1.0.0"
logger = logging.getLogger("golden-age-system")
logging.basicConfig(level=logging.INFO)


def _blueprint_sha() -> str:
    return hashlib.sha256(
        (Path(__file__).parent / "blueprint.py").read_bytes()
    ).hexdigest()


def _build_store(config: GasConfig):
    if config.sql_connection_string:
        return SqlServerStore(config.sql_connection_string)
    return VolatileStore()


def _build_publisher(config: GasConfig) -> ServiceBusPublisher | None:
    if not config.service_bus_fqdn:
        return None
    try:
        return ServiceBusPublisher(config.service_bus_fqdn)
    except Exception:
        logger.exception("Service Bus publisher init failed — outbox will queue")
        return None


class _State:
    config: GasConfig
    store: Any
    publisher: ServiceBusPublisher | None
    dispatcher: OutboxDispatcher
    pipeline: ReceiptPipeline
    genesis: GenesisLifecycle


def _wire() -> _State:
    state = _State()
    config = GasConfig.from_env()
    state.config = config
    state.store = _build_store(config)
    state.publisher = _build_publisher(config)
    state.dispatcher = OutboxDispatcher(
        state.store, state.publisher, config.outbox_dispatch_seconds
    )
    receipt_key = resolve_key(config.receipt_lick_key)
    state.pipeline = ReceiptPipeline(
        state.store,
        config,
        outbox_enqueue=lambda topic, etype, payload, cid: state.store.enqueue_outbox(
            topic, etype, payload, cid
        ),
        receipt_key=receipt_key,
    )
    state.genesis = GenesisLifecycle(
        state.store,
        config,
        capability_register_fn=lambda: capability_register(
            config, state.store, state.dispatcher, _blueprint_sha()
        ),
        gate_evaluator_fn=lambda: evaluate_gates(
            config, state.store, state.dispatcher,
            lambda: capability_register(config, state.store, state.dispatcher, _blueprint_sha()),
        ),
        certification_fn=lambda: certification_manifest(
            config, state.store, state.dispatcher,
            lambda: capability_register(config, state.store, state.dispatcher, _blueprint_sha()),
            SERVICE_VERSION,
        ),
    )
    return state


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = _wire()
    app.state.gas = state
    state.dispatcher.start()
    logger.info(
        "G.A.S. started — store=%s durable=%s bus=%s",
        state.store.backend, state.store.durable, state.publisher is not None,
    )
    yield
    state.dispatcher.stop()
    if state.publisher is not None:
        state.publisher.close()


app = FastAPI(
    title="Golden Age System (G.A.S.)",
    version=SERVICE_VERSION,
    lifespan=lifespan,
)


def _state(request: Request) -> _State:
    return request.app.state.gas


def _auth(request: Request) -> None:
    """Enforced only when GAS_AUTH_ENFORCE=true — fail-closed JWT verify."""
    state = _state(request)
    if not state.config.auth_enforce:
        return
    if not state.config.jwt_public_key:
        raise HTTPException(503, "JWT verification key not provisioned — fail-closed")
    token = request.headers.get("authorization", "")
    if not token.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer token required")
    try:
        import jwt

        jwt.decode(
            token[7:],
            state.config.jwt_public_key,
            algorithms=["RS256"],
            audience=state.config.jwt_audience,
            issuer=state.config.jwt_issuer,
            options={"require": ["exp", "iat", "iss", "aud"]},
        )
    except Exception as exc:
        raise HTTPException(401, f"JWT verification failed: {type(exc).__name__}") from exc


# --------------------------------------------------------------------------
# Health / readiness
# --------------------------------------------------------------------------


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "golden-age-system", "version": SERVICE_VERSION}


@app.get("/readyz")
def readyz(request: Request):
    state = _state(request)
    try:
        store_ok = bool(state.store.ping())
    except Exception:
        store_ok = False
    ready = store_ok
    body = {
        "ready": ready,
        "persistence": {
            "backend": state.store.backend,
            "durable": state.store.durable,
            "reachable": store_ok,
        },
        "eventing": {
            "busConfigured": state.publisher is not None,
            "dispatcherRunning": state.dispatcher.running,
            "pendingOutbox": state.store.pending_outbox_count(),
        },
        "config": state.config.surface(),
        "genesis": state.store.genesis_current()["current_state"],
    }
    if not ready:
        raise HTTPException(503, detail=body)
    return body


@app.get("/")
def root(request: Request):
    state = _state(request)
    return {
        "service": "golden-age-system",
        "system": "G.A.S. — Golden Age System",
        "version": SERVICE_VERSION,
        "executionAuthorized": False,
        "posture": "evidence-verification and certification; never a financial executor",
        "genesisState": state.store.genesis_current()["current_state"],
        "links": {
            "capabilities": "/api/v1/gas/capabilities",
            "genesis": "/api/v1/gas/genesis",
            "gates": "/api/v1/gas/gates",
            "certification": "/api/v1/gas/certification",
            "desiredState": "/api/v1/gas/desired-state",
            "observedState": "/api/v1/gas/observed-state",
            "drift": "/api/v1/gas/drift",
            "dashboard": "/api/v1/gas/dashboard",
        },
    }


# --------------------------------------------------------------------------
# Receipts + evaluation
# --------------------------------------------------------------------------


class ReceiptIn(BaseModel):
    stage: str
    tenantId: str
    transactionId: str
    correlationId: str
    causationId: str
    receiptId: str
    predecessorReceiptId: str | None = None
    observedAtUtc: str
    status: str
    evidenceSha256: str
    signature: str


class EvaluateIn(BaseModel):
    tenantId: str
    transactionId: str
    correlationId: str
    causationId: str


@app.post("/api/v1/gas/receipts", status_code=201)
def ingest_receipt(receipt: ReceiptIn, request: Request, _=Depends(_auth)):
    state = _state(request)
    try:
        return state.pipeline.ingest(receipt.model_dump())
    except ReceiptRejected as exc:
        raise HTTPException(422, {"rejected": exc.reasons}) from exc


@app.get("/api/v1/gas/receipts/{tenant_id}/{transaction_id}")
def chain_state(tenant_id: str, transaction_id: str, request: Request):
    state = _state(request)
    receipts = state.store.list_receipts(tenant_id, transaction_id)
    return {"tenantId": tenant_id, "transactionId": transaction_id,
            "receipts": receipts, "count": len(receipts)}


@app.post("/api/v1/gas/evaluate")
def evaluate(request: Request, body: EvaluateIn, _=Depends(_auth)):
    state = _state(request)
    try:
        return state.pipeline.evaluate(
            body.tenantId, body.transactionId, body.correlationId, body.causationId
        )
    except RuntimeError as exc:
        # sanitized delivery failure surface from the verifier
        raise HTTPException(502, {"error": str(exc)}) from exc


@app.get("/api/v1/gas/evaluations/{tenant_id}/{transaction_id}")
def latest_evaluation(tenant_id: str, transaction_id: str, request: Request):
    state = _state(request)
    report = state.store.latest_evaluation(tenant_id, transaction_id)
    if report is None:
        raise HTTPException(404, "no evaluation recorded for this transaction")
    return report


@app.get("/api/v1/gas/evaluations")
def list_evaluations(request: Request, limit: int = 50):
    state = _state(request)
    return {"evaluations": state.store.list_evaluations(min(limit, 200))}


# --------------------------------------------------------------------------
# Genesis lifecycle
# --------------------------------------------------------------------------


@app.get("/api/v1/gas/genesis")
def genesis_state(request: Request):
    return _state(request).genesis.current()


@app.post("/api/v1/gas/genesis/advance")
def genesis_advance(request: Request, _=Depends(_auth)):
    return _state(request).genesis.advance()


@app.post("/api/v1/gas/genesis/drive")
def genesis_drive(request: Request, _=Depends(_auth)):
    """Advance as far as verified evidence permits. Returns every attempted
    transition — blocked transitions carry their unmet criteria."""
    return _state(request).genesis.drive()


@app.get("/api/v1/gas/genesis/states")
def genesis_states():
    return {"states": list(STATES)}


# --------------------------------------------------------------------------
# Capabilities / desired state / gates / certification
# --------------------------------------------------------------------------


@app.get("/api/v1/gas/capabilities")
def capabilities(request: Request):
    state = _state(request)
    return {
        "registerId": "GAS_CAPABILITY_REGISTER",
        "capabilities": capability_register(
            state.config, state.store, state.dispatcher, _blueprint_sha()
        ),
    }


@app.get("/api/v1/gas/desired-state")
def desired():
    return desired_manifest()


@app.get("/api/v1/gas/observed-state")
def observed(request: Request):
    state = _state(request)
    return observed_state(state.config, state.store, state.dispatcher)


@app.get("/api/v1/gas/drift")
def drift(request: Request):
    state = _state(request)
    return drift_report(state.config, state.store, state.dispatcher)


@app.get("/api/v1/gas/gates")
def gates(request: Request):
    state = _state(request)
    register_fn = lambda: capability_register(
        state.config, state.store, state.dispatcher, _blueprint_sha()
    )
    results = evaluate_gates(state.config, state.store, state.dispatcher, register_fn)
    return {
        "evaluatedAtUtc": results[0]["evaluatedAtUtc"] if results else None,
        "gates": results,
        "passed": sum(1 for g in results if g["result"] == "PASS"),
        "total": len(GATE_IDS),
    }


@app.get("/api/v1/gas/certification")
def certification(request: Request):
    state = _state(request)
    register_fn = lambda: capability_register(
        state.config, state.store, state.dispatcher, _blueprint_sha()
    )
    return certification_manifest(
        state.config, state.store, state.dispatcher, register_fn, SERVICE_VERSION
    )


# --------------------------------------------------------------------------
# Operational dashboard (real state, JSON)
# --------------------------------------------------------------------------


@app.get("/api/v1/gas/dashboard")
def dashboard(request: Request):
    state = _state(request)
    register = capability_register(
        state.config, state.store, state.dispatcher, _blueprint_sha()
    )
    states: dict[str, int] = {}
    for cap in register:
        states[cap["state"]] = states.get(cap["state"], 0) + 1
    genesis = state.genesis.current()
    return {
        "system": "G.A.S. — Golden Age System",
        "version": SERVICE_VERSION,
        "persistence": {"backend": state.store.backend, "durable": state.store.durable},
        "capabilityStates": states,
        "genesis": {
            "state": genesis["current_state"],
            "stateIndex": genesis["stateIndex"],
            "totalStates": genesis["totalStates"],
            "transitions": len(genesis["history"]),
        },
        "outbox": {
            "pending": state.store.pending_outbox_count(),
            "dispatcherRunning": state.dispatcher.running,
            "dispatchedTotal": state.dispatcher.dispatched_total,
        },
        "auditEvents": state.store.audit_count(),
        "executionAuthorized": False,
    }

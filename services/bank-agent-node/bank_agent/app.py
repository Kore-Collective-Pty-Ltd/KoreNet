"""KoreNet bank-agent-node — generic per-bank observation node.

One image, deployed once per bank (env selects the bank). Two input paths:

1. Push: POST /api/v1/bank/event — universal-settlement (or the corridor
   upstream) pushes an instruction/status event for this bank's node.
2. Pull: if EDGE_INSTRUCTION_BUS_URL holds a Service Bus connection string,
   a background loop consumes the bank's subscription on the rail-events topic.

Either way, the accepted observation is canonicalised and forwarded to the
inward-confirmation-ingestor as a BANK_API statement (HMAC-signed), so the
confirmation layer sees the same observation the bank reported.

Doctrine: a conduit, never a simulator. No bank response is ever fabricated;
an ingestor rejection is surfaced, not swallowed.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import uvicorn
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bank_agent import __version__  # noqa: E402
from bank_agent import e2e  # noqa: E402
from bank_agent import heartbeat  # noqa: E402
from bank_agent import rtn  # noqa: E402
from bank_agent.config import NodeConfig, load_config  # noqa: E402
from bank_agent.forward import (  # noqa: E402
    build_statement_doc,
    post_statement,
    statement_doc_error,
)
from bank_agent.pairing import PairingGuard  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bank-agent")

SERVICE = "bank-agent-node"
_config: Optional[NodeConfig] = None
_pairing_guard: Optional[PairingGuard] = None


def _cfg() -> NodeConfig:
    global _config
    if _config is None:
        _config = load_config()
    return _config


def _guard() -> PairingGuard:
    global _pairing_guard
    if _pairing_guard is None:
        _pairing_guard = PairingGuard.from_environment()
        if _pairing_guard.state == "invalid":
            logger.error("pairing manifest invalid: %s", _pairing_guard.describe())
    return _pairing_guard


class _State:
    def __init__(self) -> None:
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.events_received = 0
        self.events_forwarded = 0
        self.events_rejected = 0
        # rail-events messages that completed without an ingestor forward
        # because they cannot form a bank-api statement (instruction echoes
        # with no account, replay envelopes, statement summaries). Counted
        # separately from rejections — nothing failed, there was simply
        # nothing to ingest.
        self.events_skipped = 0
        self.last_skip_reason: Optional[str] = None
        self.last_event_at: Optional[str] = None
        self.last_error: Optional[str] = None
        self.hold_store_error: Optional[str] = None
        self.instruction_store_error: Optional[str] = None
        self.sb_connected = False
        # RTN (rail-termination-node) surface — classification + callback truth.
        self.rtn_by_class: Dict[str, int] = {}
        self.rtn_callbacks_ok = 0
        self.rtn_callbacks_failed = 0
        self.rtn_last_callback_at: Optional[str] = None
        self.rtn_last_callback_error: Optional[str] = None
        # early-ACK surface — acceptance-for-settlement envelopes emitted to the
        # same callback surface for the escrow-release path
        self.rtn_early_acks_emitted = 0
        self.rtn_early_acks_failed = 0
        # instructionId/endToEndId -> latest observed RTN class
        self.instructions: Dict[str, Dict[str, str]] = {}
        # instruction keys already registered at universal-settlement
        # (/rtn/transfers) this process lifetime — registration is
        # idempotent server-side; the guard only avoids chatter
        self.rtn_registered: set = set()
        # outbound blocking calls currently holding a worker thread
        self.forwards_in_flight = 0
        # holdId -> hold record. Node-side claims only; each is forwarded to
        # the ingestor as evidence and a hold that cannot be evidenced is
        # never persisted.
        self.reservations: Dict[str, Dict[str, Any]] = {}
        self.blocks: Dict[str, Dict[str, Any]] = {}


_state = _State()
app = FastAPI(title="KoreNet Bank Agent Node", version=__version__)

# ---------------------------------------------------------------------------
# Hold persistence — holds survive process restarts.
#
# Holds were memory-only until 2026-12-11: the 2026-12-06 restart wiped the
# ALLOC-212/213 escrow blocks delivered on 2026-12-04. Persistence is
# write-through (atomic tmp+rename) after every evidenced mutation and loaded
# once at startup. The store only ever holds ingestor-evidenced records —
# persistence does not widen the evidence contract, it stops evidence-backed
# state evaporating on restart. HOLD_STORE_PATH="" disables persistence
# (in-memory, original behaviour); an unwritable/corrupt path is surfaced in
# /healthz-style state and logs, never silently swallowed.
# ---------------------------------------------------------------------------

_HOLD_STORE_SCHEMA = 1


def _hold_store_path() -> str:
    return os.environ.get("HOLD_STORE_PATH", "/data/bank-agent-holds.json").strip()


def _persist_holds() -> None:
    path = _hold_store_path()
    if not path:
        return
    payload = {
        "schema": _HOLD_STORE_SCHEMA,
        "persistedAt": datetime.now(timezone.utc).isoformat(),
        "reservations": _state.reservations,
        "blocks": _state.blocks,
    }
    tmp_path = f"{path}.tmp"
    try:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=1, sort_keys=True)
        os.replace(tmp_path, path)
        _state.hold_store_error = None
    except Exception as exc:  # surfaced, never hidden
        _state.hold_store_error = f"persist failed: {type(exc).__name__}: {exc}"
        logger.error("hold store persist failed: %s", exc)


def _load_holds() -> None:
    path = _hold_store_path()
    if not path or not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("schema") != _HOLD_STORE_SCHEMA:
            raise ValueError(f"unsupported schema {payload.get('schema')!r}")
        reservations = payload.get("reservations") or {}
        blocks = payload.get("blocks") or {}
        if not isinstance(reservations, dict) or not isinstance(blocks, dict):
            raise ValueError("hold store payload is malformed")
        _state.reservations.update(reservations)
        _state.blocks.update(blocks)
        logger.info(
            "hold store loaded: %d reservations, %d blocks from %s",
            len(reservations),
            len(blocks),
            path,
        )
    except Exception as exc:
        # Fail visible: the corrupt file is left in place for forensics and
        # the error is exposed on /healthz rather than masked by an empty
        # store that would read as "no holds exist".
        _state.hold_store_error = f"load failed: {type(exc).__name__}: {exc}"
        logger.error("hold store load failed for %s: %s", path, exc)


# ---------------------------------------------------------------------------
# Instruction-registry persistence — observed RTN classes survive restarts.
#
# _state.instructions was memory-only until 2026-12-20: the fleet-wide
# edge-gateway-secrets credential refresh restarted every bank-agent-node and
# wiped each node's instruction view, including DELIVERED credit evidence.
# The registry is node-observed truth (already evidenced upstream by the
# ingestor forward that produced each entry), so persisting it does not widen
# any evidence contract — it stops observed state evaporating on restart.
# Same write-through atomic tmp+rename discipline as the hold store;
# INSTRUCTION_STORE_PATH="" disables persistence (in-memory, original
# behaviour); an unwritable/corrupt path is surfaced on /readyz, never
# silently swallowed.
# ---------------------------------------------------------------------------

_INSTRUCTION_STORE_SCHEMA = 1


def _instruction_store_path() -> str:
    return os.environ.get(
        "INSTRUCTION_STORE_PATH", "/data/bank-agent-instructions.json"
    ).strip()


def _persist_instructions() -> None:
    path = _instruction_store_path()
    if not path:
        return
    payload = {
        "schema": _INSTRUCTION_STORE_SCHEMA,
        "persistedAt": datetime.now(timezone.utc).isoformat(),
        "instructions": _state.instructions,
    }
    tmp_path = f"{path}.tmp"
    try:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=1, sort_keys=True)
        os.replace(tmp_path, path)
        _state.instruction_store_error = None
    except Exception as exc:  # surfaced, never hidden
        _state.instruction_store_error = f"persist failed: {type(exc).__name__}: {exc}"
        logger.error("instruction store persist failed: %s", exc)


def _load_instructions() -> None:
    path = _instruction_store_path()
    if not path or not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("schema") != _INSTRUCTION_STORE_SCHEMA:
            raise ValueError(f"unsupported schema {payload.get('schema')!r}")
        instructions = payload.get("instructions") or {}
        if not isinstance(instructions, dict):
            raise ValueError("instruction store payload is malformed")
        for key, entry in instructions.items():
            if not isinstance(entry, dict):
                raise ValueError("instruction store payload is malformed")
            _state.instructions[key] = entry
        logger.info(
            "instruction store loaded: %d instructions from %s",
            len(instructions),
            path,
        )
    except Exception as exc:
        # Fail visible: corrupt file left in place for forensics; the error
        # surfaces on /readyz rather than an empty registry reading as
        # "nothing was ever observed".
        _state.instruction_store_error = f"load failed: {type(exc).__name__}: {exc}"
        logger.error("instruction store load failed for %s: %s", path, exc)


# Bound on simultaneous blocking outbound HTTP work. A push burst must not
# pile an unbounded number of stalled forwards (upstream timeout × retries)
# onto worker threads — each holds request memory and CPU-quota share until
# it resolves. Excess requests wait cheaply on the event loop instead of
# starving it, which is what tripped the 1s liveness probe.
_FORWARD_MAX_CONCURRENT = max(1, int(os.environ.get("FORWARD_MAX_CONCURRENT", "8")))
_outbound_sem: Optional[asyncio.Semaphore] = None


def _outbound_sem_get() -> asyncio.Semaphore:
    """Lazily create the semaphore on the serving loop. Never call this from
    the SB consumer thread — it owns a different event loop (and is serial
    anyway, so it needs no bound)."""
    global _outbound_sem
    if _outbound_sem is None:
        _outbound_sem = asyncio.Semaphore(_FORWARD_MAX_CONCURRENT)
    return _outbound_sem


async def _run_outbound(fn, *args):
    """Run a blocking outbound call (ingestor forward / RTN callback) under
    the concurrency bound, off the serving loop."""
    async with _outbound_sem_get():
        _state.forwards_in_flight += 1
        try:
            return await asyncio.to_thread(fn, *args)
        finally:
            _state.forwards_in_flight -= 1


def _emit_rtn_evidence(
    cfg: NodeConfig, event: Dict[str, Any], cid: str
) -> Optional[Dict[str, Any]]:
    """Classify the observation and, when it is evidence, emit the typed RTN
    envelope to universal-settlement. Returns the classification plus the
    callback result (or failure) — never raises, never fabricates."""
    rtn_class, basis = rtn.classify_event(event)
    _state.rtn_by_class[rtn_class] = _state.rtn_by_class.get(rtn_class, 0) + 1
    provenance = _guard().provenance()
    envelope = rtn.build_evidence_envelope(
        event,
        rtn_class,
        basis,
        cfg.bank_key,
        cfg.bank_slug,
        cfg.bank_bic,
        cfg.node_id,
        cid,
        provenance=provenance,
    )
    instruction_key = (
        envelope["instructionId"] or envelope["endToEndId"] or envelope["uetr"] or ""
    )
    if instruction_key:
        prior = _state.instructions.get(instruction_key) or {}
        history = list(prior.get("history") or [])
        history.append({"rtnClass": rtn_class, "observedAt": envelope["observedAt"]})
        _state.instructions[instruction_key] = {
            "class": rtn_class,
            "observedAt": envelope["observedAt"],
            "correlationId": prior.get("correlationId") or cid,
            "amount": envelope.get("amount") or prior.get("amount"),
            "currency": envelope.get("currency") or prior.get("currency"),
            "uetr": envelope.get("uetr") or prior.get("uetr"),
            "providerReference": (
                envelope.get("providerReference") or prior.get("providerReference")
            ),
            "history": history[-20:],
        }
        _persist_instructions()
    outcome: Dict[str, Any] = {
        "rtnClass": rtn_class,
        "classificationBasis": basis,
        "instructionId": instruction_key or None,
        "callback": "SKIPPED_NOT_EVIDENCE",
    }
    if rtn_class not in rtn.EVIDENCE_CLASSES:
        return outcome
    if not cfg.rtn_callback_enabled or not cfg.universal_settlement_url:
        outcome["callback"] = "DISABLED"
        return outcome
    # Delivered-once: an identical replayed observation must not emit a
    # second callback. Only a counterparty-accepted (2xx) delivery is marked;
    # failures and refusals leave the key unmarked so retries still flow.
    if rtn.envelope_already_delivered(envelope):
        outcome["callback"] = "DUPLICATE"
        return outcome
    # Registration-first: universal-settlement correlates evidence against
    # its transfer store and fails closed on unknown transfers. Register the
    # crossing idempotently before emitting evidence; a registration failure
    # never blocks the evidence itself, but is surfaced in the outcome.
    if instruction_key and instruction_key not in _state.rtn_registered:
        registration = rtn.build_registration_payload(
            envelope,
            cfg.bank_key,
            cfg.node_id,
            cid,
            counterparty_bic="",
        )
        if registration is not None:
            try:
                reg_result = rtn.register_rtn_transfer(
                    cfg.universal_settlement_url,
                    cfg.rtn_registration_path,
                    registration,
                )
                if reg_result["httpStatus"] in (200, 201, 202):
                    _state.rtn_registered.add(instruction_key)
                    outcome["registration"] = "REGISTERED"
                else:
                    outcome["registration"] = "REJECTED"
                    outcome["registrationHttpStatus"] = reg_result["httpStatus"]
            except Exception as exc:
                outcome["registration"] = "FAILED"
                outcome["registrationError"] = str(exc)[:200]
                logger.warning(
                    "rtn transfer registration failed cid=%s err=%s", cid, exc
                )
    try:
        result = rtn.post_rtn_evidence(
            cfg.universal_settlement_url, cfg.rtn_evidence_path, envelope
        )
    except Exception as exc:
        _state.rtn_callbacks_failed += 1
        _state.rtn_last_callback_error = f"{type(exc).__name__}: {exc}"
        logger.error("rtn callback failed cid=%s err=%s", cid, exc)
        outcome["callback"] = "FAILED"
        outcome["callbackError"] = str(exc)
        return outcome
    _state.rtn_last_callback_at = datetime.now(timezone.utc).isoformat()
    if result["httpStatus"] in (200, 201, 202):
        _state.rtn_callbacks_ok += 1
        rtn.mark_envelope_delivered(envelope)
        outcome["callback"] = "DELIVERED"
    else:
        _state.rtn_callbacks_failed += 1
        _state.rtn_last_callback_error = (
            f"universal-settlement {result['httpStatus']}: "
            f"{result['callbackResponse'][:120]}"
        )
        outcome["callback"] = "REJECTED"
        outcome["callbackHttpStatus"] = result["httpStatus"]

    # Early ACK — a second, distinctly-typed envelope when the observation is
    # beneficiary-side acceptance-for-settlement. Drives escrow release ahead
    # of posting; CREDIT_EVIDENCE remains the finality trigger. An untrusted
    # observation must never reach the release path: acceptance that no bank
    # authenticated is suppressed, not merely marked.
    acked, ack_basis = rtn.detect_early_ack(event)
    if acked:
        if not provenance.get("trusted"):
            outcome["earlyAck"] = "SUPPRESSED_UNTRUSTED"
        else:
            outcome["earlyAck"] = (
                "DISABLED" if not cfg.rtn_early_ack_enabled else "PENDING"
            )
        if cfg.rtn_early_ack_enabled and provenance.get("trusted"):
            ack_env = rtn.build_early_ack_envelope(
                event,
                ack_basis,
                cfg.bank_key,
                cfg.bank_slug,
                cfg.bank_bic,
                cfg.node_id,
                cid,
                provenance=provenance,
            )
            if rtn.envelope_already_delivered(ack_env):
                outcome["earlyAck"] = "DUPLICATE"
                return outcome
            try:
                result = rtn.post_rtn_evidence(
                    cfg.universal_settlement_url, cfg.rtn_evidence_path, ack_env
                )
            except Exception as exc:
                _state.rtn_early_acks_failed += 1
                _state.rtn_last_callback_error = (
                    f"early-ack {type(exc).__name__}: {exc}"
                )
                logger.error("rtn early-ack callback failed cid=%s err=%s", cid, exc)
                outcome["earlyAck"] = "FAILED"
                outcome["earlyAckError"] = str(exc)
                return outcome
            _state.rtn_last_callback_at = datetime.now(timezone.utc).isoformat()
            if result["httpStatus"] in (200, 201, 202):
                _state.rtn_early_acks_emitted += 1
                rtn.mark_envelope_delivered(ack_env)
                outcome["earlyAck"] = "DELIVERED"
            else:
                _state.rtn_early_acks_failed += 1
                _state.rtn_last_callback_error = (
                    f"early-ack universal-settlement {result['httpStatus']}: "
                    f"{result['callbackResponse'][:120]}"
                )
                outcome["earlyAck"] = "REJECTED"
                outcome["earlyAckHttpStatus"] = result["httpStatus"]
    return outcome


@app.get("/health")
@app.get("/health/live")
async def health() -> Dict[str, Any]:
    cfg = _cfg()
    return {
        "status": "ok",
        "service": SERVICE,
        "version": __version__,
        "bank": cfg.bank_key,
        "bankSlug": cfg.bank_slug,
        "bic": cfg.bank_bic,
        "nodeId": cfg.node_id,
        "startedAt": _state.started_at,
    }


@app.get("/readyz")
@app.get("/health/ready")
async def readyz() -> JSONResponse:
    """Local wiring only — never does outbound I/O on a probe path."""
    cfg = _cfg()
    gaps = cfg.unmet_requirements()
    return JSONResponse(
        status_code=200,
        content={
            "status": (
                "ready"
                if not gaps
                and not _state.hold_store_error
                and not _state.instruction_store_error
                else "degraded"
            ),
            "degraded": bool(gaps)
            or bool(_state.hold_store_error)
            or bool(_state.instruction_store_error),
            "unmetRequirements": gaps,
            "holdStoreError": _state.hold_store_error,
            "instructionStoreError": _state.instruction_store_error,
            "serviceBusConnected": _state.sb_connected,
            # Audit health dimensions — this node type is an internal conduit
            # (no bank credentials by design), so counterpartAuth is explicitly
            # not-applicable rather than implied.
            "healthDimensions": {
                "process": "up",
                "internalRegistration": "not-applicable (no registry write)",
                "counterpartAuthConfigured": "not-applicable (conduit, no bank credentials)",
                "sessionReadiness": "not-applicable",
                "inboundChannel": (
                    "connected" if _state.sb_connected else "not-connected"
                ),
                "syncFreshness": "not-applicable",
                "externalConnectivity": "not-applicable",
            },
        },
    )


@app.get("/api/v1/bank/status")
def status() -> Dict[str, Any]:
    cfg = _cfg()
    return {
        "service": SERVICE,
        "version": __version__,
        "bank": {
            "key": cfg.bank_key,
            "slug": cfg.bank_slug,
            "bic": cfg.bank_bic,
            "name": cfg.bank_name,
        },
        "forwarding": {
            "ingestorUrl": cfg.ingestor_url,
            "webhookSecretConfigured": cfg.webhook_secret_present,
        },
        "pairing": _guard().describe(),
        "instructions": {
            "serviceBusConfigured": cfg.sb_connection_present,
            "topic": cfg.sb_topic,
            "subscription": cfg.sb_subscription,
            "universalSettlementUrl": cfg.universal_settlement_url,
        },
        "rtn": {
            "callbackEnabled": cfg.rtn_callback_enabled,
            "evidencePath": cfg.rtn_evidence_path,
            "byClass": dict(_state.rtn_by_class),
            "callbacksOk": _state.rtn_callbacks_ok,
            "callbacksFailed": _state.rtn_callbacks_failed,
            "lastCallbackAt": _state.rtn_last_callback_at,
            "lastCallbackError": _state.rtn_last_callback_error,
            "earlyAckEnabled": cfg.rtn_early_ack_enabled,
            "earlyAcksEmitted": _state.rtn_early_acks_emitted,
            "earlyAcksFailed": _state.rtn_early_acks_failed,
            "trackedInstructions": len(_state.instructions),
        },
        "counters": {
            "eventsReceived": _state.events_received,
            "eventsForwarded": _state.events_forwarded,
            "eventsRejected": _state.events_rejected,
            "eventsSkipped": _state.events_skipped,
            "lastSkipReason": _state.last_skip_reason,
            "forwardsInFlight": _state.forwards_in_flight,
            "forwardMaxConcurrent": _FORWARD_MAX_CONCURRENT,
            "lastEventAt": _state.last_event_at,
            "lastError": _state.last_error,
        },
    }


# RTN class -> instruction lifecycle status. CREDIT_EVIDENCE is the only
# terminal "paid" state; everything else is an intermediate observation.
_INSTRUCTION_STATUS = {
    rtn.CLASS_INSTRUCTION: "LODGED",
    rtn.CLASS_STATUS_UPDATE: "IN_PROGRESS",
    rtn.CLASS_DEBIT_ADVICE: "DEBIT_CONFIRMED",
    rtn.CLASS_CREDIT_EVIDENCE: "DELIVERED",
    rtn.CLASS_REJECTION: "REJECTED",
    rtn.CLASS_EARLY_ACK: "ACCEPTED_FOR_SETTLEMENT",
    rtn.CLASS_UNKNOWN: "OBSERVED",
}


def _instruction_record(key: str, entry: Dict[str, str]) -> Dict[str, Any]:
    latest_class = entry.get("class", rtn.CLASS_UNKNOWN)
    return {
        "instructionId": key,
        "status": _INSTRUCTION_STATUS.get(latest_class, "OBSERVED"),
        "rtnClass": latest_class,
        "delivered": latest_class == rtn.CLASS_CREDIT_EVIDENCE,
        "observedAt": entry.get("observedAt"),
        "correlationId": entry.get("correlationId"),
        "amount": entry.get("amount"),
        "currency": entry.get("currency"),
        "uetr": entry.get("uetr"),
        "providerReference": entry.get("providerReference"),
        "history": entry.get("history") or [],
    }


@app.get("/api/v1/bank/instructions")
def list_instructions() -> Dict[str, Any]:
    """Read surface for the instruction tracker: every instructionId/UETR the
    node has classified, with its latest observed RTN class. A key absent here
    was never observed by this node — absence is not 'unknown', it is 'not seen'."""
    items = [_instruction_record(k, v) for k, v in _state.instructions.items()]
    items.sort(key=lambda i: i.get("observedAt") or "")
    return {"count": len(items), "instructions": items}


@app.get("/api/v1/bank/instructions/{instruction_id}")
def instruction_status(instruction_id: str) -> JSONResponse:
    """Status check for one instruction. DELIVERED means terminal beneficiary
    credit evidence (CREDIT_EVIDENCE) was observed — not merely accepted."""
    entry = _state.instructions.get(instruction_id)
    if entry is None:
        # Also match on correlationId — callers often only have the dispatch cid.
        for key, value in _state.instructions.items():
            if value.get("correlationId") == instruction_id:
                entry, instruction_id = value, key
                break
    if entry is None:
        return JSONResponse(
            status_code=404,
            content={
                "error": "INSTRUCTION_NOT_OBSERVED",
                "instructionId": instruction_id,
            },
        )
    return JSONResponse(
        status_code=200,
        content=_instruction_record(instruction_id, entry),
    )


@app.post("/api/v1/bank/event")
async def receive_event(
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Receive a pushed bank instruction/observation; forward to the ingestor."""
    cfg = _cfg()
    cid = x_correlation_id or str(uuid.uuid4())
    guard = _guard()
    decision = guard.check(
        cfg.node_id,
        claimed_pairing_id=request.headers.get("X-KoreNet-Pairing-Id"),
        operation="PAYMENT_INSTRUCTION",
        message_class=request.headers.get("X-KoreNet-Message-Class"),
    )
    if not decision.allowed:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=403,
            content={
                "error": "PAIRING_DENIED",
                "reason": decision.reason,
                "correlationId": cid,
            },
        )
    raw = await request.body()
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"error": "body must be JSON", "correlationId": cid},
        )
    if isinstance(event, dict):
        event["pairing"] = guard.provenance()
    _state.events_received += 1
    _state.last_event_at = datetime.now(timezone.utc).isoformat()
    try:
        result = await _run_outbound(
            post_statement,
            cfg.ingestor_url,
            event,
            cfg.bank_key,
            cfg.node_id,
        )
    except Exception as exc:
        _state.events_rejected += 1
        _state.last_error = f"{type(exc).__name__}: {exc}"
        logger.error("forward failed cid=%s err=%s", cid, exc)
        return JSONResponse(
            status_code=502,
            content={
                "error": "INGESTOR_FORWARD_FAILED",
                "message": str(exc),
                "correlationId": cid,
            },
        )
    ok = result["httpStatus"] in (200, 201)
    if ok:
        _state.events_forwarded += 1
    else:
        _state.events_rejected += 1
        _state.last_error = (
            f"ingestor {result['httpStatus']}: {result['ingestorResponse'][:120]}"
        )
    rtn_outcome = (
        await _run_outbound(_emit_rtn_evidence, cfg, event, cid) if ok else None
    )
    return JSONResponse(
        status_code=200 if ok else 502,
        content={"correlationId": cid, "forwarded": ok, "rtn": rtn_outcome, **result},
    )


@app.post("/api/v1/{bank_slug}/agent/ledger-event")
@app.post("/api/v1/bank/ledger-event")
async def ingest_ledger_event(
    request: Request,
    bank_slug: str = "",
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Ingest a bank-observed ledger entry forwarded by bank-ledger-ingestion.

    Observation intake only: the entry is forwarded to the ingestor as a
    BANK_API statement under this node's bank identity. No funds move, no
    ledger is written, and a slug that is not this bank's is refused.
    """
    cfg = _cfg()
    cid = x_correlation_id or str(uuid.uuid4())
    decision = _guard().check(
        cfg.node_id,
        claimed_pairing_id=request.headers.get("X-KoreNet-Pairing-Id"),
        operation="LEDGER_SYNC",
        message_class=request.headers.get("X-KoreNet-Message-Class"),
    )
    if not decision.allowed:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=403,
            content={
                "accepted": False,
                "correlationId": cid,
                "reason": decision.reason,
            },
        )
    if bank_slug and bank_slug != cfg.bank_slug:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=409,
            content={
                "accepted": False,
                "correlationId": cid,
                "reason": f"slug '{bank_slug}' does not match this node ({cfg.bank_slug})",
            },
        )
    raw = await request.body()
    try:
        entry = json.loads(raw)
    except json.JSONDecodeError:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=422,
            content={
                "accepted": False,
                "correlationId": cid,
                "reason": "body must be JSON",
            },
        )
    _state.events_received += 1
    _state.last_event_at = datetime.now(timezone.utc).isoformat()
    event = {
        "messageType": "LEDGER_ENTRY_OBSERVED",
        "bank": cfg.bank_key,
        "bankBic": cfg.bank_bic,
        "nodeId": cfg.node_id,
        "correlationId": cid,
        "entry": entry,
        "observedAt": _state.last_event_at,
        "pairing": _guard().provenance(),
    }
    try:
        result = await _run_outbound(
            post_statement, cfg.ingestor_url, event, cfg.bank_key, cfg.node_id
        )
    except Exception as exc:
        _state.events_rejected += 1
        _state.last_error = f"{type(exc).__name__}: {exc}"
        return JSONResponse(
            status_code=502,
            content={"accepted": False, "correlationId": cid, "reason": str(exc)},
        )
    ok = result["httpStatus"] in (200, 201)
    if ok:
        _state.events_forwarded += 1
    else:
        _state.events_rejected += 1
        _state.last_error = (
            f"ingestor {result['httpStatus']}: {result['ingestorResponse'][:120]}"
        )
    rtn_outcome = (
        await _run_outbound(_emit_rtn_evidence, cfg, event, cid) if ok else None
    )
    return JSONResponse(
        status_code=200 if ok else 502,
        content={"accepted": ok, "correlationId": cid, "rtn": rtn_outcome, **result},
    )


@app.post("/api/v1/e2e/envelope")
async def receive_e2e(
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
    x_korenet_e2e_signature: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Edge-to-edge ingress: a peer bank node (or the QSM relay) delivers an
    instruction/evidence envelope. The HMAC signature over the raw body is
    verified first — an unsigned or mis-signed envelope is refused outright,
    never processed."""
    cfg = _cfg()
    cid = x_correlation_id or str(uuid.uuid4())
    raw = await request.body()
    if not e2e.verify_body(raw, x_korenet_e2e_signature or ""):
        _state.events_rejected += 1
        return JSONResponse(
            status_code=401,
            content={"error": "E2E_SIGNATURE_INVALID", "correlationId": cid},
        )
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"error": "body must be JSON", "correlationId": cid},
        )
    if doc.get("schema") != "korenet.edge-to-edge.v1" or not isinstance(
        doc.get("envelope"), dict
    ):
        return JSONResponse(
            status_code=422,
            content={"error": "not an edge-to-edge envelope", "correlationId": cid},
        )
    # An envelope addressed to another bank must never be processed here.
    target = str(doc.get("targetBic") or "").strip().upper()
    if target and cfg.bank_bic and target != cfg.bank_bic.upper():
        _state.events_rejected += 1
        return JSONResponse(
            status_code=409,
            content={
                "error": "E2E_TARGET_MISMATCH",
                "reason": f"envelope targets {target}, this node is " f"{cfg.bank_bic}",
                "correlationId": cid,
            },
        )
    event = dict(doc["envelope"])
    event["e2e"] = {
        "transport": "edge-to-edge",
        "sourceNode": doc.get("sourceNode"),
        "sourceBic": doc.get("sourceBic"),
        "sentAt": doc.get("sentAt"),
        "signatureVerified": True,
    }
    _state.events_received += 1
    _state.last_event_at = datetime.now(timezone.utc).isoformat()
    try:
        result = await _run_outbound(
            post_statement,
            cfg.ingestor_url,
            event,
            cfg.bank_key,
            cfg.node_id,
        )
    except Exception as exc:
        _state.events_rejected += 1
        _state.last_error = f"{type(exc).__name__}: {exc}"
        logger.error("e2e forward failed cid=%s err=%s", cid, exc)
        return JSONResponse(
            status_code=502,
            content={
                "error": "INGESTOR_FORWARD_FAILED",
                "message": str(exc),
                "correlationId": cid,
            },
        )
    ok = result["httpStatus"] in (200, 201)
    if ok:
        _state.events_forwarded += 1
    else:
        _state.events_rejected += 1
        _state.last_error = (
            f"ingestor {result['httpStatus']}: " f"{result['ingestorResponse'][:120]}"
        )
    rtn_outcome = (
        await _run_outbound(_emit_rtn_evidence, cfg, event, cid) if ok else None
    )
    return JSONResponse(
        status_code=200 if ok else 502,
        content={
            "correlationId": cid,
            "forwarded": ok,
            "rtn": rtn_outcome,
            "e2eSource": doc.get("sourceNode"),
            **result,
        },
    )


# ---------------------------------------------------------------------------
# Funds holds — reservations and beneficiary blocks.
#
# The standing payment flow reserves source-vault funds before dispatch
# (reserveBeforeInstruction); a block records a hold in favour of a named
# beneficiary. Both are node-side claims evidenced by an ingestor forward —
# a hold that cannot be evidenced is never persisted. Releases are one-way:
# a released hold never returns to ACTIVE.
# ---------------------------------------------------------------------------

_HOLD_TYPES = {
    "reservation": ("FUNDS_RESERVATION", "FUNDS_RESERVATION_RELEASE"),
    "block": ("FUNDS_BLOCK", "FUNDS_BLOCK_RELEASE"),
}


def _hold_store(kind: str) -> Dict[str, Dict[str, Any]]:
    return _state.reservations if kind == "reservation" else _state.blocks


def _parse_amount(raw: Any) -> Optional[str]:
    """Validate an amount: exact decimal string, strictly positive. Same
    contract as the ingestor's bank-api parser — floats are refused."""
    if not isinstance(raw, str):
        return None
    try:
        from decimal import Decimal

        value = Decimal(raw)
    except Exception:
        return None
    if not value.is_finite() or value <= 0:
        return None
    return str(value)


def _hold_guard(request: Request, cid: str) -> Optional[JSONResponse]:
    decision = _guard().check(
        _cfg().node_id,
        claimed_pairing_id=request.headers.get("X-KoreNet-Pairing-Id"),
        operation="INSTRUCTION_INGEST",
        message_class=request.headers.get("X-KoreNet-Message-Class"),
    )
    if decision.allowed:
        return None
    _state.events_rejected += 1
    return JSONResponse(
        status_code=403,
        content={
            "error": "PAIRING_DENIED",
            "reason": decision.reason,
            "correlationId": cid,
        },
    )


async def _create_hold(request: Request, kind: str) -> JSONResponse:
    cfg = _cfg()
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    denied = _hold_guard(request, cid)
    if denied is not None:
        return denied
    raw = await request.body()
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"error": "body must be JSON", "correlationId": cid},
        )
    account = str(doc.get("account") or "").strip()
    amount = _parse_amount(doc.get("amount"))
    currency = str(doc.get("currency") or "").strip().upper()
    in_favour_of = str(doc.get("inFavourOf") or doc.get("beneficiary") or "").strip()
    if not account or not amount or not currency:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=422,
            content={
                "error": "account, amount (decimal string) and currency "
                "are required",
                "correlationId": cid,
            },
        )
    if kind == "block" and not in_favour_of:
        _state.events_rejected += 1
        return JSONResponse(
            status_code=422,
            content={
                "error": "inFavourOf is required — a block must name the "
                "party the funds are held in favour of",
                "correlationId": cid,
            },
        )
    hold_id = str(
        doc.get("holdId")
        or doc.get("reservationId")
        or doc.get("blockId")
        or uuid.uuid4()
    )
    store = _hold_store(kind)
    existing = store.get(hold_id)
    if existing is not None:
        return JSONResponse(
            status_code=200,
            content={"correlationId": cid, "existing": True, "hold": existing},
        )
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "holdId": hold_id,
        "kind": kind,
        "status": "ACTIVE",
        "account": account,
        "amount": amount,
        "currency": currency,
        "inFavourOf": in_favour_of or None,
        "purpose": doc.get("purpose"),
        "paymentReference": doc.get("paymentReference"),
        "createdAt": now,
        "correlationId": cid,
        "pairing": _guard().provenance(),
    }
    create_type = _HOLD_TYPES[kind][0]
    event = {
        "bankId": cfg.bank_key,
        "messageType": create_type,
        "eventType": create_type,
        "account": account,
        "direction": "HOLD",
        "amount": amount,
        "currency": currency,
        "reference": hold_id,
        "valueDate": now[:10],
        "hold": record,
        "channel": "bank-agent-node/funds-hold",
        "observedAt": now,
        "correlationId": cid,
        "pairing": _guard().provenance(),
    }
    try:
        result = await asyncio.to_thread(
            post_statement,
            cfg.ingestor_url,
            event,
            cfg.bank_key,
            cfg.node_id,
        )
    except Exception as exc:
        _state.events_rejected += 1
        _state.last_error = f"{type(exc).__name__}: {exc}"
        return JSONResponse(
            status_code=502,
            content={
                "error": "INGESTOR_FORWARD_FAILED",
                "message": str(exc),
                "correlationId": cid,
            },
        )
    if result["httpStatus"] not in (200, 201):
        # No unevidenced holds — the ingestor refused the claim, so the node
        # does not persist it either. The rejection is surfaced, not masked.
        _state.events_rejected += 1
        _state.last_error = (
            f"ingestor {result['httpStatus']}: " f"{result['ingestorResponse'][:120]}"
        )
        return JSONResponse(
            status_code=502,
            content={"error": "INGESTOR_REJECTED_HOLD", "correlationId": cid, **result},
        )
    record["evidenceForwarded"] = True
    store[hold_id] = record
    _persist_holds()
    _state.events_received += 1
    _state.events_forwarded += 1
    _state.last_event_at = now
    return JSONResponse(
        status_code=201,
        content={"correlationId": cid, "forwarded": True, "hold": record},
    )


async def _release_hold(request: Request, kind: str, hold_id: str) -> JSONResponse:
    cfg = _cfg()
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    denied = _hold_guard(request, cid)
    if denied is not None:
        return denied
    record = _hold_store(kind).get(hold_id)
    if record is None:
        return JSONResponse(
            status_code=404,
            content={
                "error": "HOLD_NOT_FOUND",
                "holdId": hold_id,
                "correlationId": cid,
            },
        )
    if record.get("status") == "RELEASED":
        return JSONResponse(
            status_code=409,
            content={
                "error": "HOLD_ALREADY_RELEASED",
                "holdId": hold_id,
                "correlationId": cid,
            },
        )
    raw = await request.body()
    try:
        doc = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return JSONResponse(
            status_code=422,
            content={"error": "body must be JSON", "correlationId": cid},
        )
    now = datetime.now(timezone.utc).isoformat()
    release_type = _HOLD_TYPES[kind][1]
    event = {
        "bankId": cfg.bank_key,
        "messageType": release_type,
        "eventType": release_type,
        "account": record["account"],
        "direction": "RELEASE",
        "amount": record["amount"],
        "currency": record["currency"],
        "reference": hold_id,
        "valueDate": now[:10],
        "release": {
            "holdId": hold_id,
            "releasedAt": now,
            "reason": doc.get("reason"),
        },
        "channel": "bank-agent-node/funds-hold",
        "observedAt": now,
        "correlationId": cid,
        "pairing": _guard().provenance(),
    }
    try:
        result = await asyncio.to_thread(
            post_statement,
            cfg.ingestor_url,
            event,
            cfg.bank_key,
            cfg.node_id,
        )
    except Exception as exc:
        _state.events_rejected += 1
        _state.last_error = f"{type(exc).__name__}: {exc}"
        return JSONResponse(
            status_code=502,
            content={
                "error": "INGESTOR_FORWARD_FAILED",
                "message": str(exc),
                "correlationId": cid,
            },
        )
    if result["httpStatus"] not in (200, 201):
        # Release not evidenced — the hold stays ACTIVE so it can be retried
        # or reconciled, never silently dropped.
        _state.events_rejected += 1
        _state.last_error = (
            f"ingestor {result['httpStatus']}: " f"{result['ingestorResponse'][:120]}"
        )
        return JSONResponse(
            status_code=502,
            content={
                "error": "INGESTOR_REJECTED_RELEASE",
                "correlationId": cid,
                **result,
            },
        )
    record["status"] = "RELEASED"
    record["releasedAt"] = now
    _persist_holds()
    _state.events_received += 1
    _state.events_forwarded += 1
    _state.last_event_at = now
    return JSONResponse(
        status_code=200,
        content={
            "correlationId": cid,
            "forwarded": True,
            "released": True,
            "hold": record,
        },
    )


@app.post("/api/v1/bank/reservation")
async def create_reservation(request: Request) -> JSONResponse:
    """Reserve source-vault funds ahead of dispatch (reserveBeforeInstruction).
    The reservation is evidenced by the ingestor forward — it is never a
    settlement claim."""
    return await _create_hold(request, "reservation")


@app.get("/api/v1/bank/reservations")
def list_reservations() -> Dict[str, Any]:
    return {"reservations": list(_state.reservations.values())}


@app.post("/api/v1/bank/reservation/{hold_id}/release")
async def release_reservation(hold_id: str, request: Request) -> JSONResponse:
    return await _release_hold(request, "reservation", hold_id)


@app.post("/api/v1/bank/block")
async def create_block(request: Request) -> JSONResponse:
    """Block funds in favour of a named beneficiary (inFavourOf required).
    Same evidence contract as a reservation."""
    return await _create_hold(request, "block")


@app.get("/api/v1/bank/blocks")
def list_blocks() -> Dict[str, Any]:
    return {"blocks": list(_state.blocks.values())}


@app.post("/api/v1/bank/block/{hold_id}/release")
async def release_block(hold_id: str, request: Request) -> JSONResponse:
    return await _release_hold(request, "block", hold_id)


# ---------------------------------------------------------------------------
# Service Bus consumer — instructions arrive on the bank's subscription.
# ---------------------------------------------------------------------------

_SB_BACKOFF_MIN_S = 2
_SB_BACKOFF_MAX_S = 300
# Matches the subscription maxDeliveryCount convention used by the ledger
# sync worker: after this many deliveries the message is dead-lettered rather
# than abandoned into an infinite redelivery loop.
_SB_MAX_DELIVERY_ATTEMPTS = 5


async def _sb_loop(cfg: NodeConfig) -> None:
    try:
        from azure.servicebus.aio import ServiceBusClient  # type: ignore
    except ImportError:
        logger.warning("azure-servicebus not installed; SB pull disabled")
        return
    conn = os.environ.get("EDGE_INSTRUCTION_BUS_URL", "")
    if not conn:
        return
    backoff = _SB_BACKOFF_MIN_S
    while True:
        try:
            client = ServiceBusClient.from_connection_string(conn)
            async with client:
                receiver = client.get_subscription_receiver(
                    cfg.sb_topic, cfg.sb_subscription
                )
                async with receiver:
                    _state.sb_connected = True
                    backoff = _SB_BACKOFF_MIN_S
                    async for msg in receiver:
                        try:
                            event = json.loads(bytes(b"".join(msg.body)).decode())
                            # bankId scope guard: subscriptions are unfiltered
                            # broadcasts, so every bank's agent sees every
                            # event. An event claiming another bank must never
                            # be forwarded as this bank's observation — and an
                            # event with no bankId cannot be attributed at all.
                            # Both complete here; nothing is misfiled.
                            claimed = str(event.get("bankId") or "").strip().upper()
                            if claimed and claimed != cfg.bank_key.upper():
                                _state.events_received += 1
                                await receiver.complete_message(msg)
                                continue
                            if not claimed:
                                _state.events_received += 1
                                _state.last_error = (
                                    "event missing bankId; completed without "
                                    "forwarding (unattributable)"
                                )
                                await receiver.complete_message(msg)
                                continue
                            event["pairing"] = _guard().provenance()
                            # rail-events carries far more than bank-api
                            # statement observations: instruction dispatches
                            # without an account, replay envelopes, statement
                            # summaries, alert events. Anything that cannot
                            # form a valid statement doc would earn a certain
                            # ingestor 422 — and after the delivery budget,
                            # a dead-letter — for a message that was never
                            # meant to be ingested. Complete it instead; the
                            # RTN classification below still runs so the
                            # observation reaches universal-settlement.
                            doc = build_statement_doc(cfg.bank_key, cfg.node_id, event)
                            skip_reason = statement_doc_error(doc)
                            if skip_reason is not None:
                                _state.events_received += 1
                                _state.events_skipped += 1
                                _state.last_skip_reason = (
                                    f"{skip_reason} "
                                    f"(eventType={event.get('eventType') or event.get('messageType') or '?'})"
                                )
                                logger.info(
                                    "rail-events message is not a bank-api "
                                    "statement; completing without ingestor "
                                    "forward: %s",
                                    _state.last_skip_reason,
                                )
                                try:
                                    await asyncio.to_thread(
                                        _emit_rtn_evidence,
                                        cfg,
                                        event,
                                        str(uuid.uuid4()),
                                    )
                                except Exception as exc:  # noqa: BLE001
                                    logger.warning(
                                        "rtn evidence emit failed for "
                                        "skipped event: %s",
                                        exc,
                                    )
                                await receiver.complete_message(msg)
                                continue
                            result = await asyncio.to_thread(
                                post_statement,
                                cfg.ingestor_url,
                                event,
                                cfg.bank_key,
                                cfg.node_id,
                                doc,
                            )
                            _state.events_received += 1
                            if result["httpStatus"] in (200, 201):
                                await asyncio.to_thread(
                                    _emit_rtn_evidence,
                                    cfg,
                                    event,
                                    str(uuid.uuid4()),
                                )
                                _state.events_forwarded += 1
                                _state.last_event_at = datetime.now(
                                    timezone.utc
                                ).isoformat()
                                await receiver.complete_message(msg)
                            elif (
                                getattr(msg, "delivery_count", 1)
                                >= _SB_MAX_DELIVERY_ATTEMPTS
                            ):
                                # Terminal rejection: the ingestor keeps
                                # refusing — dead-letter instead of cycling.
                                _state.events_rejected += 1
                                _state.last_error = (
                                    f"ingestor {result['httpStatus']}; "
                                    "delivery budget exhausted, dead-lettered"
                                )
                                await receiver.dead_letter_message(
                                    msg,
                                    reason="IngestorRejected",
                                    error_description=(
                                        "inward-confirmation-ingestor "
                                        f"returned {result['httpStatus']}"
                                    ),
                                )
                            else:
                                # Counterpart refused or errored: abandon so
                                # the message is redelivered. Never count a
                                # non-accepted event as forwarded.
                                _state.events_rejected += 1
                                _state.last_error = (
                                    f"ingestor {result['httpStatus']}: "
                                    + str(result.get("ingestorResponse"))[:120]
                                )
                                await receiver.abandon_message(msg)
                        except Exception as exc:
                            _state.events_rejected += 1
                            _state.last_error = f"{type(exc).__name__}: {exc}"
                            try:
                                await receiver.abandon_message(msg)
                            except Exception:
                                raise
        except Exception as exc:
            _state.sb_connected = False
            _state.last_error = f"ServiceBus: {exc}"
            logger.error("sb loop dropped, reconnecting in %ss: %s", backoff, exc)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, _SB_BACKOFF_MAX_S)


@app.on_event("startup")
async def _startup() -> None:
    cfg = _cfg()
    _load_holds()
    _load_instructions()
    logger.info(
        "bank-agent-node starting bank=%s sb=%s ingestor=%s",
        cfg.bank_key,
        cfg.sb_connection_present,
        cfg.ingestor_url,
    )
    if cfg.sb_connection_present:
        # The AMQP consumer runs on its own thread + event loop. The azure
        # servicebus client performs long blocking handshakes/churn that
        # would starve uvicorn's loop and trip the health probes.
        import threading

        threading.Thread(
            target=lambda: asyncio.run(_sb_loop(cfg)),
            name="sb-consumer",
            daemon=True,
        ).start()

    # Observer-tier self-report: emits NodeHeartbeat evidence to
    # OBS_EVIDENCE_URL when configured — no-op otherwise. The agent's own
    # claim of liveness, correctly AgentSelfReport-provenanced.
    heartbeat.schedule_from_environment(__version__)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

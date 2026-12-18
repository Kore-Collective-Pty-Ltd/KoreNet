"""KoreNet KoreInternal — KRPT KOREINTERNAL staff account & ops payment
lifecycle surface.

KoreInternal is the staff/internal equivalent of the KoreUp consumer
surface: the same lifecycle trigger set (REGISTER, ACCOUNT_CREATE,
IDENTITY_BIND, BALANCE_UPDATE, PAYMENT, PAYOUT, REFUND, DISPUTE, SUSPEND,
RESTORE) emitted under ``KRPT.KOREINTERNAL.*`` for operator-side account
administration and ops payment intents.

Doctrine (AGENTS.md): KoreInternal is an observability and intent-record
service — it is NOT a money mover, and holding staff scope grants no
financial authority. Every mutation endpoint:

* records an INTENT record only (in-memory, optionally mirrored to Redis),
* emits the corresponding ``KRPT.KOREINTERNAL.*`` trigger event to the log
  stream as structured JSON,
* returns ``{"status": "INTENT_RECORDED", "executed": false, ...}`` with a
  ``correlationId``.

It never claims a payment executed, posted, settled, or credited. All
financial writes stay gated behind the existing KoreNet settlement
services and their confirmation-phrase / PNR-preflight controls — ops
staff intents are subject to the same MAKER_CHECKER / OPERATOR
authorization modes as the consumer triggers they mirror.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Canonical payment-truth controls (services/shared), optional import: the
# intent dedupe index gains a durable PaymentDedupe backing so replay /
# mutation conflicts survive restart. When shared modules are not shipped,
# the in-memory index remains (documented degradation, never silent).
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from config import KoreInternalConfig, load_config  # noqa: E402

_config = load_config()
logging.basicConfig(level=getattr(logging, _config.log_level, logging.INFO))
logger = logging.getLogger("koreinternal")

SERVICE = "koreinternal"
CAPABILITY = "KOREINTERNAL"
API_PREFIX = "/api/v1/koreinternal"
__version__ = "0.1.0"

# Trigger metadata mirroring the KOREUP catalog set (specSection 28) under
# the internal capability id. The canonical catalog remains the source of
# truth for authorization posture.
TRIGGERS: Dict[str, Dict[str, str]] = {
    "REGISTER": {
        "id": "KRPT.KOREINTERNAL.REGISTER",
        "kind": "WORKFLOW",
        "risk": "MEDIUM",
        "authorization": "SERVICE",
        "mode": "VALIDATE",
    },
    "ACCOUNT_CREATE": {
        "id": "KRPT.KOREINTERNAL.ACCOUNT_CREATE",
        "kind": "WORKFLOW",
        "risk": "MEDIUM",
        "authorization": "SERVICE",
        "mode": "VALIDATE",
    },
    "IDENTITY_BIND": {
        "id": "KRPT.KOREINTERNAL.IDENTITY_BIND",
        "kind": "WORKFLOW",
        "risk": "HIGH",
        "authorization": "SERVICE",
        "mode": "VALIDATE",
    },
    "BALANCE_UPDATE": {
        "id": "KRPT.KOREINTERNAL.BALANCE_UPDATE",
        "kind": "WORKFLOW",
        "risk": "HIGH",
        "authorization": "SERVICE",
        "mode": "VALIDATE",
    },
    "PAYMENT": {
        "id": "KRPT.KOREINTERNAL.PAYMENT",
        "kind": "WORKFLOW",
        "risk": "CRITICAL",
        "authorization": "MAKER_CHECKER",
        "mode": "APPROVAL_REQUIRED",
    },
    "PAYOUT": {
        "id": "KRPT.KOREINTERNAL.PAYOUT",
        "kind": "WORKFLOW",
        "risk": "CRITICAL",
        "authorization": "MAKER_CHECKER",
        "mode": "APPROVAL_REQUIRED",
    },
    "REFUND": {
        "id": "KRPT.KOREINTERNAL.REFUND",
        "kind": "COMPENSATION",
        "risk": "HIGH",
        "authorization": "MAKER_CHECKER",
        "mode": "VALIDATE",
    },
    "DISPUTE": {
        "id": "KRPT.KOREINTERNAL.DISPUTE",
        "kind": "ESCALATION",
        "risk": "HIGH",
        "authorization": "SERVICE",
        "mode": "VALIDATE",
    },
    "SUSPEND": {
        "id": "KRPT.KOREINTERNAL.SUSPEND",
        "kind": "COMMAND",
        "risk": "HIGH",
        "authorization": "OPERATOR",
        "mode": "VALIDATE",
    },
    "RESTORE": {
        "id": "KRPT.KOREINTERNAL.RESTORE",
        "kind": "COMMAND",
        "risk": "HIGH",
        "authorization": "MAKER_CHECKER",
        "mode": "VALIDATE",
    },
}

_DOCTRINE_NOTE = (
    "Intent record only — nothing was executed, posted, or credited. "
    "Financial writes stay gated behind KoreNet settlement services."
)


class IntentStore:
    """In-memory intent/proposal store with an optional Redis mirror.

    Redis is best-effort: if REDIS_URL is set but the driver or broker is
    unavailable the store degrades to memory-only and reports that
    honestly via /ready — the record is still written locally, never
    silently dropped.
    """

    def __init__(self, redis_url: str = "") -> None:
        self._mem: Dict[str, Dict[str, Any]] = {}
        self._by_account: Dict[str, List[str]] = {}
        self._redis = None
        self.backend = "memory"
        if redis_url:
            try:
                import redis  # type: ignore

                self._redis = redis.Redis.from_url(
                    redis_url, socket_timeout=2, socket_connect_timeout=2
                )
                self._redis.ping()
                self.backend = "redis+memory"
                logger.info("koreinternal intent store: redis mirror active")
            except Exception as exc:  # noqa: BLE001 — surface, never hide
                self._redis = None
                logger.warning(
                    "koreinternal intent store: redis unavailable (%s); "
                    "running memory-only",
                    exc,
                )

    def put(self, record: Dict[str, Any]) -> None:
        self._mem[record["intentId"]] = record
        account = record.get("accountId")
        if account:
            self._by_account.setdefault(str(account), []).append(record["intentId"])
        if self._redis is not None:
            try:
                self._redis.set(
                    f"koreinternal:intent:{record['intentId']}", json.dumps(record)
                )
            except Exception as exc:  # noqa: BLE001
                logger.error("redis intent write failed: %s", exc)

    def get(self, intent_id: str) -> Optional[Dict[str, Any]]:
        return self._mem.get(intent_id)

    def probe(self) -> Dict[str, Any]:
        """Ping the configured backends. Raises when the memory store — the
        floor this service cannot function without — is unusable; reports the
        Redis mirror truthfully rather than claiming it."""
        if self._mem is None:
            raise RuntimeError("memory store not initialised")
        redis_ok = None
        if self._redis is not None:
            self._redis.ping()
            redis_ok = True
        return {"backend": self.backend, "redisMirror": redis_ok}

    def for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [
            self._mem[i] for i in self._by_account.get(account_id, []) if i in self._mem
        ]

    def all(self) -> List[Dict[str, Any]]:
        return list(self._mem.values())


class _State:
    def __init__(self) -> None:
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.intents_recorded = 0
        self.rejected = 0
        self.last_error: Optional[str] = None


_state = _State()
_store = IntentStore(_config.redis_url)
# Idempotency index: caller key (idempotencyKey|paymentId|intentId) ->
# intentId. A retried/duplicated submission returns the original record —
# never a second intent (payment id + instruction hash contract).
_dedupe_index: Dict[str, str] = {}

# Durable canonical dedupe (payment_truth.PaymentDedupe on a JSONL store) —
# same (kind, caller-key) + instruction-hash semantics as _dedupe_index but
# survives restart and is shared across replicas on the same filesystem.
# KOREINTERNAL_DEDUPE_PATH overrides; default <KOREINTERNAL_DATA_DIR>/dedupe.jsonl.
_pt = _tw.payment_truth() if _tw is not None else None
_DEDUPE_PATH = (
    os.environ.get("KOREINTERNAL_DEDUPE_PATH", "").strip()
    or os.path.join(
        os.environ.get("KOREINTERNAL_DATA_DIR", "/var/lib/koreinternal"),
        "dedupe.jsonl",
    )
)
_payment_dedupe = (
    _tw.build_dedupe(_pt, path=_DEDUPE_PATH, service=SERVICE)
    if _tw is not None and _pt is not None
    else None
)
_dedupe_warned = False


def _canonical_dedupe_check(
    intent_kind: str, dedupe_key: str, ihash: str
) -> Optional[str]:
    """Durable dedupe probe. Returns an error string on conflict/unresolvable
    duplicate, else None. Never raises — dedupe failure degrades to the
    in-memory index (which still fails closed on mutation within a process).
    """
    global _dedupe_warned
    if _payment_dedupe is None:
        return None
    try:
        res = _payment_dedupe.check(
            f"{intent_kind}:{dedupe_key}", ihash, channel="intent"
        )
    except _pt.DedupeConflict:
        return (
            f"{dedupe_key!r} was already recorded under a different "
            "instruction hash — mutation/replay conflict (fail-closed)"
        )
    except Exception as exc:  # noqa: BLE001 - audit layer must not 500 intake
        if not _dedupe_warned:
            _dedupe_warned = True
            logger.error("canonical dedupe check failed: %s", exc)
        return None
    if res.duplicate:
        # Durable record exists but this process never saw it (restart) —
        # the in-memory index cannot resolve the original intent, so fail
        # closed exactly like the unresolvable-prior branch below.
        return "dedupe_duplicate"
    return None


app = FastAPI(title="KoreNet KoreInternal", version=__version__)


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    """Guarantee a correlationId on every response, including errors."""
    correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Correlation-Id"] = correlation_id
    return response


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id(request: Request, payload: Dict[str, Any]) -> str:
    return str(
        payload.get("correlationId")
        or getattr(request.state, "correlation_id", None)
        or uuid.uuid4()
    )


def _emit_krpt(
    trigger: Dict[str, str], record: Dict[str, Any], correlation_id: str
) -> None:
    """Emit the KRPT trigger event to the log stream. This is the event of
    record for the intent — KoreInternal never publishes payment
    instructions."""
    event = {
        "schema": "krpt.trigger.v1",
        "triggerId": trigger["id"],
        "capability": CAPABILITY,
        "kind": trigger["kind"],
        "risk": trigger["risk"],
        "authorization": trigger["authorization"],
        "mode": trigger["mode"],
        "auditClassification": "FINANCIAL",
        "dataClassification": "PII",
        "source": SERVICE,
        "correlationId": correlation_id,
        "intentId": record["intentId"],
        "emittedAt": _utcnow(),
        "payload": record["payload"],
    }
    if _config.servicebus_namespace:
        event["eventBusTarget"] = {
            "namespace": _config.servicebus_namespace,
            "topic": _config.servicebus_topic,
        }
    logger.info("KRPT_EVENT %s", json.dumps(event, sort_keys=True))


async def _record_intent(
    request: Request, trigger_key: str, intent_kind: str
) -> JSONResponse:
    trigger = TRIGGERS[trigger_key]
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("object expected")
    except Exception:
        _state.rejected += 1
        cid = getattr(request.state, "correlation_id", str(uuid.uuid4()))
        return JSONResponse(
            {
                "status": "REJECTED",
                "correlationId": cid,
                "triggerId": trigger["id"],
                "error": "invalid JSON body",
            },
            400,
        )

    correlation_id = _correlation_id(request, payload)
    intent_payload = {k: v for k, v in payload.items() if k != "correlationId"}
    ihash = hashlib.sha256(
        json.dumps(
            {"kind": intent_kind, "payload": intent_payload},
            sort_keys=True, default=str,
        ).encode("utf-8")
    ).hexdigest()
    dedupe_key = str(
        payload.get("idempotencyKey")
        or payload.get("paymentId")
        or payload.get("intentId")
        or ""
    ).strip()
    if dedupe_key:
        prior_id = _dedupe_index.get(f"{intent_kind}:{dedupe_key}")
        if prior_id is not None:
            prior = _store.get(prior_id)
            if prior is None:
                return JSONResponse(
                    {
                        "status": "REJECTED",
                        "correlationId": correlation_id,
                        "error": "dedupe_conflict",
                        "detail": "original intent not resolvable — "
                        "refusing to record a second (fail-closed)",
                    },
                    409,
                )
            if prior.get("instructionHash") != ihash:
                # Same caller key, mutated instruction — ambiguous, fail
                # closed; never silently record a mutated intent.
                return JSONResponse(
                    {
                        "status": "REJECTED",
                        "correlationId": correlation_id,
                        "error": "dedupe_conflict",
                        "detail": f"{dedupe_key!r} was already recorded "
                        "under a different instruction hash — mutation/"
                        "replay conflict (fail-closed)",
                    },
                    409,
                )
            body: Dict[str, Any] = {
                "status": "INTENT_RECORDED",
                "deduplicated": True,
                "correlationId": correlation_id,
                "triggerId": trigger["id"],
                "intentId": prior["intentId"],
                "kind": prior["kind"],
                "executed": False,
                "recordedAt": prior["receivedAt"],
                "canonicalEvidenceClass": None,
                "note": _DOCTRINE_NOTE,
            }
            if prior.get("accountId"):
                body["accountId"] = prior["accountId"]
            return JSONResponse(body, 200)
    if dedupe_key:
        # Durable canonical dedupe (survives restart): only reached when the
        # in-memory index missed — i.e. a post-restart replay or a
        # cross-replica submission. A durable duplicate whose original intent
        # this process cannot resolve fails closed; a mutated instruction
        # conflicts. Neither is silently recorded as a second intent.
        canonical_err = _canonical_dedupe_check(intent_kind, dedupe_key, ihash)
        if canonical_err is not None:
            _state.rejected += 1
            return JSONResponse(
                {
                    "status": "REJECTED",
                    "correlationId": correlation_id,
                    "error": "dedupe_conflict",
                    "detail": canonical_err
                    if canonical_err != "dedupe_duplicate"
                    else "intent was already recorded durably but the "
                    "original record is not resolvable after restart — "
                    "refusing to record a second (fail-closed)",
                },
                409,
            )
    record = {
        "intentId": f"{SERVICE}-{uuid.uuid4()}",
        "triggerId": trigger["id"],
        "kind": intent_kind,
        "status": "INTENT_RECORDED",
        "executed": False,
        "correlationId": correlation_id,
        "accountId": payload.get("accountId"),
        "receivedAt": _utcnow(),
        "instructionHash": ihash,
        # Store the caller-supplied fields minus transport metadata so the
        # intent view shows what was proposed — never what was posted.
        "payload": intent_payload,
    }
    _store.put(record)
    if dedupe_key:
        _dedupe_index[f"{intent_kind}:{dedupe_key}"] = record["intentId"]
    _state.intents_recorded += 1
    _emit_krpt(trigger, record, correlation_id)

    body: Dict[str, Any] = {
        "status": "INTENT_RECORDED",
        "correlationId": correlation_id,
        "triggerId": trigger["id"],
        "intentId": record["intentId"],
        "kind": intent_kind,
        "executed": False,
        "recordedAt": record["receivedAt"],
        "canonicalEvidenceClass": None,
        "note": _DOCTRINE_NOTE,
    }
    if record["accountId"]:
        body["accountId"] = record["accountId"]
    return JSONResponse(body, 202)


# ── health / status ────────────────────────────────────────────────────


@app.get("/health")
@app.get("/healthz")
async def health() -> Dict[str, Any]:
    probe = _store.probe()
    return {"status": "ok", "service": SERVICE, "version": __version__, "store": probe}


@app.get("/ready")
async def ready() -> Dict[str, Any]:
    try:
        probe = _store.probe()
    except Exception as exc:  # noqa: BLE001 — readiness must report, not crash
        return JSONResponse(
            {"status": "not_ready", "service": SERVICE, "reason": str(exc)},
            status_code=503,
        )
    return {
        "status": "ready",
        "service": SERVICE,
        "version": __version__,
        "capability": CAPABILITY,
        "storeBackend": probe["backend"],
        "redisMirror": probe["redisMirror"],
        "eventBusConfigured": bool(_config.servicebus_namespace),
    }


@app.get("/status")
async def status() -> Dict[str, Any]:
    try:
        store_probe = _store.probe()
    except Exception as exc:  # noqa: BLE001
        store_probe = {"error": str(exc)}
    return {
        "service": SERVICE,
        "version": __version__,
        "startedAt": _state.started_at,
        "intentsRecorded": _state.intents_recorded,
        "rejected": _state.rejected,
        "triggers": {k: v["id"] for k, v in TRIGGERS.items()},
        "lastError": _state.last_error,
        "store": store_probe,
    }


# ── staff lifecycle mutation endpoints (intent records only) ──────────


@app.post(f"{API_PREFIX}/register")
async def register(request: Request) -> JSONResponse:
    return await _record_intent(request, "REGISTER", "register")


@app.post(f"{API_PREFIX}/account")
async def account_create(request: Request) -> JSONResponse:
    return await _record_intent(request, "ACCOUNT_CREATE", "account-create")


@app.post(f"{API_PREFIX}/identity/bind")
async def identity_bind(request: Request) -> JSONResponse:
    return await _record_intent(request, "IDENTITY_BIND", "identity-bind")


@app.post(f"{API_PREFIX}/balance-update")
async def balance_update(request: Request) -> JSONResponse:
    """Records a proposed balance adjustment as an intent. KoreInternal
    never mutates balances — settlement services own that write path."""
    return await _record_intent(request, "BALANCE_UPDATE", "balance-update")


@app.post(f"{API_PREFIX}/payment-intent")
async def payment_intent(request: Request) -> JSONResponse:
    return await _record_intent(request, "PAYMENT", "payment-intent")


@app.post(f"{API_PREFIX}/payout-intent")
async def payout_intent(request: Request) -> JSONResponse:
    return await _record_intent(request, "PAYOUT", "payout-intent")


@app.post(f"{API_PREFIX}/refund-intent")
async def refund_intent(request: Request) -> JSONResponse:
    return await _record_intent(request, "REFUND", "refund-intent")


@app.post(f"{API_PREFIX}/dispute")
async def dispute(request: Request) -> JSONResponse:
    return await _record_intent(request, "DISPUTE", "dispute")


@app.post(f"{API_PREFIX}/suspend")
async def suspend(request: Request) -> JSONResponse:
    return await _record_intent(request, "SUSPEND", "suspend")


@app.post(f"{API_PREFIX}/restore")
async def restore(request: Request) -> JSONResponse:
    return await _record_intent(request, "RESTORE", "restore")


# ── read-only views ────────────────────────────────────────────────────


@app.get(f"{API_PREFIX}/balance/{{account_id}}")
async def balance_view(account_id: str, request: Request) -> JSONResponse:
    """Read-only intent/proposal view for an account. This is NOT an
    authoritative balance — no funds value is ever returned as posted."""
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    intents = _store.for_account(account_id)
    return JSONResponse(
        {
            "status": "PROPOSAL_VIEW",
            "correlationId": correlation_id,
            "accountId": account_id,
            "balance": None,
            "balanceAuthoritative": False,
            "note": (
                "Intent/proposal records only; authoritative balances "
                "live in KoreNet settlement services."
            ),
            "intents": intents,
        },
        200,
    )


@app.get(f"{API_PREFIX}/intent/{{intent_id}}")
async def get_intent(intent_id: str, request: Request) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    record = _store.get(intent_id)
    if record is None:
        return JSONResponse(
            {
                "status": "NOT_FOUND",
                "correlationId": correlation_id,
                "intentId": intent_id,
            },
            404,
        )
    return JSONResponse(record, 200)


@app.get(f"{API_PREFIX}/intents")
async def list_intents(
    request: Request, accountId: Optional[str] = None
) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))
    records = _store.for_account(accountId) if accountId else _store.all()
    return JSONResponse(
        {
            "status": "ok",
            "correlationId": correlation_id,
            "count": len(records),
            "intents": records,
        },
        200,
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=_config.port)

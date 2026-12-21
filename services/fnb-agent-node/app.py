"""KoreNet FNB Agent.Node — HTTP surface.

The KoreNet-side member of the bank-rail Agent.Node fleet for FNB. It observes
what the bank reports, canonicalises it, writes an append-only shadow-ledger
entry, and publishes a canonical event to Azure Service Bus. Everything
downstream — ledger sync, reconciliation, UAL/ULL, Sentinel — consumes from the
bus. This node calls none of them directly.

WHAT THIS NODE CANNOT DO, BY CONSTRUCTION:
  * It has no payment, transfer, release, posting or reversal endpoint.
  * Its readiness probes are gated by ``probe.assert_probe_safe``.
  * Its handshake vocabulary excludes every financial-execution verb.
  * Observing a bank event never creates a ledger entry; posting is a separate,
    recorded, database-deduplicated act.

It fails closed: without credentials it serves /health, reports an honest
CREDENTIAL_PENDING on /readiness, and refuses ingestion.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

import handshake  # noqa: E402
import readiness as readiness_module  # noqa: E402
import rtn  # noqa: E402
import shadow_ledger  # noqa: E402
import states  # noqa: E402
from eventbus import EventPublisher, PublishError  # noqa: E402
from fastapi import Body, FastAPI, Header, Request  # noqa: E402
from fastapi.responses import JSONResponse, PlainTextResponse  # noqa: E402

import schemas  # noqa: E402
from config import ConfigurationError, load_config  # noqa: E402

VERSION = "1.0.0"
SERVICE = "fnb-agent-node"

app = FastAPI(title="KoreNet FNB Agent.Node", version=VERSION)

_config = load_config()


def _ec(code: str) -> str:
    """Bank-scoped error code — an event must name the bank that raised it."""
    return f"{_config.bank_id}_{code}"


_publisher = EventPublisher(_config.service_bus_namespace, source=SERVICE)
_store = shadow_ledger.LedgerStore()

_started_at = datetime.now(timezone.utc)
_last_heartbeat: Optional[str] = None
_last_readiness: Optional[Dict[str, Any]] = None
# Evidence-path health: a heartbeat that cannot publish is alive but its
# evidence path is broken — that must be a visible dimension, not hidden
# behind HTTP 200.
_consecutive_publish_failures = 0
_last_publish_error: Optional[str] = None

# RTN emission posture — counters surface in the node descriptor. A failed
# callback is counted and logged, never retold as delivered.
_rtn_state: Dict[str, Any] = {
    "byClass": {},
    "callbacksOk": 0,
    "callbacksFailed": 0,
    "lastCallbackAt": None,
    "lastCallbackError": None,
    # early-ACK surface — acceptance-for-settlement envelopes emitted to the
    # same callback surface for the escrow-release path
    "earlyAcksEmitted": 0,
    "earlyAcksFailed": 0,
}


def _log(correlation_id: str, severity: str, message: str, **data: Any) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": SERVICE,
                "correlationId": correlation_id,
                "severity": severity,
                "message": message,
                **({"data": data} if data else {}),
            },
            default=str,
        )
        + "\n"
    )
    sys.stdout.flush()


def _corr(header: Optional[str]) -> str:
    return header or str(uuid.uuid4())


def _evaluate(
    correlation_id: str, *, include_network: bool = True, deep: bool = True
) -> Dict[str, Any]:
    global _last_readiness
    report = readiness_module.evaluate_readiness(
        _config,
        publisher=_publisher,
        store=_store,
        correlation_id=correlation_id,
        include_network=include_network,
        deep=deep,
    )
    # Only a DEEP evaluation may overwrite the cached report. A shallow result
    # says "configured", not "verified", and letting the kubelet's frequent
    # shallow probe overwrite a deep result would make /metrics report
    # unverified dependencies as healthy.
    if deep:
        _last_readiness = report
    return report


# ---------------------------------------------------------------- observability
@app.get("/health")
@app.get("/health/live")
def health() -> Dict[str, Any]:
    """Liveness — 200 whenever the process is up, regardless of credentials.

    Deliberately independent of bank reachability: a node that correctly reports
    "FNB is unreachable" is a working node, and restarting it would destroy the
    only thing telling us the rail is down.
    """
    return {
        "status": "ok",
        "service": SERVICE,
        "version": VERSION,
        "nodeId": _config.agent_node_id,
        "environment": _config.environment,
        "startedAt": _started_at.isoformat(),
    }


@app.get("/health/ready")
@app.get("/readyz")
def ready(x_correlation_id: Optional[str] = Header(default=None)) -> JSONResponse:
    """Kubernetes readiness — local wiring only, no outbound calls of any kind.

    Shallow by design. Network probing lives on /readiness. Doing dependency I/O
    here would let an FNB, Service Bus or database slowdown roll every replica
    out of service, and would hammer each dependency once per probe period per
    pod. Pod readiness must mean "this process can serve", not "every downstream
    system is healthy".
    """
    correlation_id = _corr(x_correlation_id)
    report = _evaluate(correlation_id, include_network=False, deep=False)
    serving = report["state"] not in (
        states.State.FAILED.value,
        states.State.NOT_CONFIGURED.value,
    )
    return JSONResponse(
        status_code=200 if serving else 503,
        content={
            "status": "ready" if serving else "not-ready",
            "service": SERVICE,
            "state": report["state"],
            "correlationId": correlation_id,
            "blockingGaps": report["blockingGaps"],
        },
    )


@app.get("/readiness")
@app.get("/api/v1/fnb/agent/readiness")
def full_readiness(
    x_correlation_id: Optional[str] = Header(default=None),
    format: str = "json",
) -> Any:
    """Full A..O readiness evaluation in READINESS_ONLY mode."""
    correlation_id = _corr(x_correlation_id)
    report = _evaluate(correlation_id, include_network=True)

    try:
        event = schemas.build_event(
            event_type=schemas.AGENT_READINESS,
            producer=SERVICE,
            environment=_config.environment,
            bank_id=_config.bank_id,
            node_id=_config.agent_node_id,
            correlation_id=correlation_id,
            payload={
                "state": report["state"],
                "productionReady": report["productionReady"],
                "blockingGaps": report["blockingGaps"],
                "checks": report["checks"],
            },
        )
        _publisher.publish(event)
    except (PublishError, schemas.SchemaViolation) as exc:
        _log(correlation_id, "MEDIUM", "readiness event not published", error=str(exc))

    if _store.configured():
        try:
            _store.record_readiness(
                node_id=_config.agent_node_id,
                bank_id=_config.bank_id,
                environment=_config.environment,
                state=report["state"],
                checks=report["checks"],
                blocking_gaps=report["blockingGaps"],
                correlation_id=correlation_id,
            )
        except Exception as exc:  # noqa: BLE001
            _log(
                correlation_id,
                "MEDIUM",
                "readiness snapshot not persisted",
                error=str(exc),
            )

    if format == "text":
        return PlainTextResponse(readiness_module.summarise(report))
    return JSONResponse(status_code=200, content=report)


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    """Prometheus exposition. Counters are read from the database, never cached
    optimistically — a stale "last successful sync" is worse than none."""
    report = _last_readiness or _evaluate(
        str(uuid.uuid4()), include_network=False, deep=False
    )
    lines = [
        "# HELP fnb_agent_node_up Node process is serving.",
        "# TYPE fnb_agent_node_up gauge",
        f'fnb_agent_node_up{{node="{_config.agent_node_id}",environment="{_config.environment}"}} 1',
        "# HELP fnb_agent_node_readiness_state Current readiness state (1 for the active state).",
        "# TYPE fnb_agent_node_readiness_state gauge",
    ]
    for state in states.State:
        active = 1 if state.value == report["state"] else 0
        lines.append(
            f'fnb_agent_node_readiness_state{{state="{state.value}",bank="{_config.bank_id}"}} {active}'
        )

    lines += [
        "# HELP fnb_agent_node_check Per-check verdict (1=PASS).",
        "# TYPE fnb_agent_node_check gauge",
    ]
    for check in report.get("checks", []):
        passed = 1 if check["verdict"] == "PASS" else 0
        lines.append(
            f'fnb_agent_node_check{{check="{check["check"]}",verdict="{check["verdict"]}"}} {passed}'
        )

    cert = next(
        (c for c in report.get("checks", []) if c["check"] == states.CERTIFICATE_CHAIN),
        None,
    )
    days = (cert or {}).get("evidence", {}).get("daysUntilExpiry")
    if isinstance(days, int):
        lines += [
            "# HELP fnb_agent_node_certificate_days_remaining Days until the bank certificate expires.",
            "# TYPE fnb_agent_node_certificate_days_remaining gauge",
            f"fnb_agent_node_certificate_days_remaining {days}",
        ]

    try:
        db_metrics = _store.metrics()
    except Exception:  # noqa: BLE001 - metrics must never take the node down
        db_metrics = {}

    for metric, label, values in (
        (
            "fnb_shadow_ledger_entries",
            "ledger_state",
            db_metrics.get("shadowLedgerEntriesByState", {}),
        ),
        ("fnb_ledger_sync_total", "outcome", db_metrics.get("ledgerSyncByOutcome", {})),
        (
            "fnb_reconciliation_total",
            "verdict",
            db_metrics.get("reconciliationByVerdict", {}),
        ),
    ):
        lines.append(f"# TYPE {metric} gauge")
        for key, value in (values or {}).items():
            lines.append(f'{metric}{{{label}="{key}"}} {value}')

    lines += [
        "# HELP fnb_agent_node_eventbus_enabled Service Bus publishing is available.",
        "# TYPE fnb_agent_node_eventbus_enabled gauge",
        f"fnb_agent_node_eventbus_enabled {1 if _publisher.enabled() else 0}",
        "# HELP fnb_agent_node_publish_failures Consecutive EventBus publish failures",
        "# TYPE fnb_agent_node_publish_failures gauge",
        f"fnb_agent_node_publish_failures {_consecutive_publish_failures}",
    ]
    return PlainTextResponse(
        "\n".join(lines) + "\n", media_type="text/plain; version=0.0.4"
    )


# ---------------------------------------------------------------- node identity
@app.get("/api/v1/fnb/agent/descriptor")
def descriptor() -> Dict[str, Any]:
    """The node's own declaration. Contains references, never secret values."""
    return {
        "service": SERVICE,
        "version": VERSION,
        "node": _config.public_descriptor(),
        "protocol": handshake.local_identity(_config),
        "lastHeartbeatAt": _last_heartbeat,
        "lastReadinessState": (_last_readiness or {}).get("state"),
        "evidencePath": {
            "consecutivePublishFailures": _consecutive_publish_failures,
            "lastPublishError": _last_publish_error,
            "degraded": _consecutive_publish_failures > 0,
        },
        "rtn": dict(_rtn_state),
    }


@app.post("/api/v1/fnb/agent/heartbeat")
def heartbeat(x_correlation_id: Optional[str] = Header(default=None)) -> JSONResponse:
    global _last_heartbeat, _consecutive_publish_failures, _last_publish_error
    correlation_id = _corr(x_correlation_id)
    _last_heartbeat = datetime.now(timezone.utc).isoformat()
    published = False
    try:
        event = schemas.build_event(
            event_type=schemas.AGENT_HEARTBEAT,
            producer=SERVICE,
            environment=_config.environment,
            bank_id=_config.bank_id,
            node_id=_config.agent_node_id,
            correlation_id=correlation_id,
            payload={
                "nodeId": _config.agent_node_id,
                "status": "alive",
                "lastReadinessState": (_last_readiness or {}).get("state"),
                "uptimeSeconds": int(
                    (datetime.now(timezone.utc) - _started_at).total_seconds()
                ),
            },
        )
        _publisher.publish(event)
        published = True
        _consecutive_publish_failures = 0
        _last_publish_error = None
    except (PublishError, schemas.SchemaViolation) as exc:
        _consecutive_publish_failures += 1
        _last_publish_error = f"{type(exc).__name__}: {exc}"
        _log(correlation_id, "MEDIUM", "heartbeat not published", error=str(exc))

    return JSONResponse(
        status_code=200,
        content={
            "nodeId": _config.agent_node_id,
            "heartbeatAt": _last_heartbeat,
            "published": published,
            "evidencePath": ("healthy" if published else "degraded"),
            "consecutivePublishFailures": _consecutive_publish_failures,
            "lastPublishError": _last_publish_error,
            "correlationId": correlation_id,
        },
    )


@app.post("/api/v1/fnb/agent/handshake")
def peer_handshake(
    offer: Dict[str, Any] = Body(...),
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Negotiate with the bank-facing node. Incompatible peers are rejected."""
    correlation_id = _corr(x_correlation_id)
    try:
        result = handshake.negotiate(offer, _config, correlation_id=correlation_id)
    except handshake.HandshakeRejected as exc:
        _log(correlation_id, "MEDIUM", "handshake rejected", reason=str(exc))
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("HANDSHAKE_REJECTED"),
            message=str(exc),
            severity="MEDIUM",
            context={"peerNodeId": offer.get("nodeId")},
        )
        return JSONResponse(
            status_code=409,
            content=handshake.rejection(str(exc), correlation_id=correlation_id),
        )
    _log(
        correlation_id,
        "INFO",
        "handshake accepted",
        peerNodeId=result["peer"]["nodeId"],
    )
    return JSONResponse(status_code=200, content=result)


# ---------------------------------------------------------------- ingestion
@app.post("/api/v1/fnb/agent/ledger-event")
async def ingest_ledger_event(
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
    x_causation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Ingest a bank-reported ledger event into the shadow ledger.

    This is an OBSERVATION intake. It records that FNB says something happened.
    It does not post to the primary ledger, does not move funds, and does not
    make the observation true — reconciliation decides whether our book agrees.
    """
    correlation_id = _corr(x_correlation_id)
    raw = await request.json()

    # A payload claiming another bank's identity must never post against this
    # node's shadow ledger. Absent bankId stays governed by the node's own
    # configured identity; a mismatched one is a misroute — fail closed.
    claimed_bank = str(raw.get("bankId") or "").strip().upper()
    if claimed_bank and claimed_bank != _config.bank_id.upper():
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("EVENT_BANK_MISMATCH"),
            message=(
                f"payload bankId={claimed_bank} does not match this node's "
                f"bank {_config.bank_id}; refusing to record"
            ),
            category="settlement",
            severity="HIGH",
            context={"rawPayloadSha256": shadow_ledger.raw_payload_hash(raw)},
        )
        return JSONResponse(
            status_code=422,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": f"bankId mismatch: payload claims {claimed_bank}, "
                f"this node serves {_config.bank_id}",
            },
        )

    if not _config.enabled:
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": "node disabled (FNB_NODE_ENABLED=false)",
            },
        )

    if not _store.configured():
        # Refuse rather than accept-and-forget. Returning 202 without durable
        # storage would tell FNB we hold an event we have actually dropped.
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("SHADOW_LEDGER_UNAVAILABLE"),
            message="shadow ledger datastore not configured; ingestion refused",
            category="settlement",
            severity="HIGH",
        )
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": "shadow ledger datastore unavailable; the event was NOT stored — "
                "retry after the datastore is restored",
            },
        )

    try:
        canonical = shadow_ledger.canonicalize(
            raw,
            bank_id=_config.bank_id,
            environment=_config.environment,
            source_node_id=_config.bank_agent_node_id,
            destination_node_id=_config.agent_node_id,
        )
        idempotency_key = shadow_ledger.derive_idempotency_key(canonical)
    except (
        shadow_ledger.CanonicalisationError,
        shadow_ledger.UnidentifiableEventError,
    ) as exc:
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("EVENT_UNPROCESSABLE"),
            message=str(exc),
            category="settlement",
            severity="HIGH",
            context={"rawPayloadSha256": shadow_ledger.raw_payload_hash(raw)},
        )
        return JSONResponse(
            status_code=422,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": str(exc),
                "rawPayloadSha256": shadow_ledger.raw_payload_hash(raw),
            },
        )

    try:
        stored = _store.record_observation(
            canonical,
            raw_hash=shadow_ledger.raw_payload_hash(raw),
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            causation_id=x_causation_id,
        )
    except Exception as exc:  # noqa: BLE001
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("SHADOW_LEDGER_WRITE_FAILED"),
            message=f"{type(exc).__name__}: {exc}",
            category="settlement",
            severity="CRITICAL",
        )
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": "shadow ledger write failed; the event was NOT stored",
            },
        )

    if stored["duplicate"]:
        if stored.get("conflict"):
            # Same authoritative identifier, different economic content. That is a
            # bank-side integrity break, not a redelivery. It is recorded as a
            # reconciliation mismatch and alerted — never quietly acknowledged.
            _log(
                correlation_id,
                "CRITICAL",
                "bank restated an event with different content",
                shadowId=stored["shadowId"],
                idempotencyKey=idempotency_key[:16],
            )
            _publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec("EVENT_IDENTITY_CONFLICT"),
                message=(
                    "the bank re-sent an event under an identifier we already hold, with "
                    "different amount, currency, direction or reference"
                ),
                category="settlement",
                severity="CRITICAL",
                context={
                    "shadowId": stored["shadowId"],
                    "storedCanonicalSha256": stored.get("storedCanonicalSha256"),
                    "presentedCanonicalSha256": stored.get("presentedCanonicalSha256"),
                },
            )
            try:
                _store.record_reconciliation(
                    shadow_id=stored["shadowId"],
                    bank_id=_config.bank_id,
                    environment=_config.environment,
                    verdict="REFERENCE_MISMATCH",
                    source_side={
                        "presentedCanonicalSha256": stored.get(
                            "presentedCanonicalSha256"
                        )
                    },
                    correlation_id=correlation_id,
                    difference={
                        "storedCanonicalSha256": stored.get("storedCanonicalSha256")
                    },
                )
            except Exception as exc:  # noqa: BLE001
                _log(correlation_id, "HIGH", "conflict not persisted", error=str(exc))

            return JSONResponse(
                status_code=409,
                content={
                    "accepted": False,
                    "duplicate": True,
                    "conflict": True,
                    "correlationId": correlation_id,
                    "shadowId": stored["shadowId"],
                    "reason": "an event with this identifier is already held with different "
                    "economic content; recorded as REFERENCE_MISMATCH for "
                    "reconciliation rather than overwritten",
                },
            )

        # Already observed, identical content. Acknowledge without re-publishing
        # so no second downstream posting can be scheduled for the same event.
        # envelopeDrift means the bank observation is identical but transport
        # annotations differ — recorded at MEDIUM, not suppressed silently and
        # not a CRITICAL integrity conflict.
        _log(
            correlation_id,
            "MEDIUM" if stored.get("envelopeDrift") else "INFO",
            "duplicate bank event suppressed"
            + (" (envelope drift only)" if stored.get("envelopeDrift") else ""),
            shadowId=stored["shadowId"],
            idempotencyKey=idempotency_key[:16],
        )
        return JSONResponse(
            status_code=200,
            content={
                "accepted": True,
                "duplicate": True,
                "correlationId": correlation_id,
                "shadowId": stored["shadowId"],
                "idempotencyKey": idempotency_key,
                "ledgerState": stored.get("ledgerState"),
                "reconciliationState": stored.get("reconciliationState"),
            },
        )

    published = False
    try:
        event = schemas.build_event(
            event_type=schemas.LEDGER_TRANSACTION_CANONICALIZED,
            producer=SERVICE,
            environment=_config.environment,
            bank_id=_config.bank_id,
            node_id=_config.agent_node_id,
            correlation_id=correlation_id,
            causation_id=x_causation_id,
            payload={
                "shadowId": stored["shadowId"],
                "idempotencyKey": idempotency_key,
                "canonical": {
                    **canonical,
                    "eventTimestamp": canonical["eventTimestamp"].isoformat(),
                },
                "rawPayloadSha256": shadow_ledger.raw_payload_hash(raw),
            },
        )
        # message_id == idempotency key so a redelivery is traceable. Correctness
        # does not depend on it: the shadow ledger's UNIQUE idempotency_key and
        # the single-posting index are what actually prevent a double posting.
        _publisher.publish(event, message_id=idempotency_key)
        published = True
    except (PublishError, schemas.SchemaViolation) as exc:
        # Durably stored but unpublished. The sync worker sweeps CANONICALIZED
        # rows, so the event is recoverable by replay rather than lost.
        _log(
            correlation_id,
            "HIGH",
            "canonicalised event stored but not published",
            shadowId=stored["shadowId"],
            error=str(exc),
        )
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("EVENT_PUBLISH_FAILED"),
            message=str(exc),
            category="settlement",
            severity="HIGH",
            context={"shadowId": stored["shadowId"]},
        )

    confirmation_forwarded = _forward_to_inward_confirmation(
        canonical, raw, correlation_id=correlation_id
    )
    rtn_outcome = _emit_rtn_evidence(canonical, raw, correlation_id)
    if rtn_outcome.get("callback") == "FAILED":
        # The observation is durably held; a refused/unreachable callback is
        # reported — the settlement leg must not mistake silence for evidence.
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("RTN_CALLBACK_FAILED"),
            message="ledger event stored but RTN evidence callback to "
            "universal-settlement failed",
            category="settlement",
            severity="HIGH",
            context={"shadowId": stored["shadowId"]},
        )
    if confirmation_forwarded is False:
        # The observation is durably held in the shadow ledger; a refused or
        # unreachable confirmation endpoint does not un-store it. Reported so
        # the payment-confirmation sweep knows the evidence is still pending.
        _publisher.publish_error(
            correlation_id=correlation_id,
            error_code=_ec("CONFIRMATION_FORWARD_FAILED"),
            message="ledger event stored but forward to inward-confirmation-ingestor failed",
            category="settlement",
            severity="HIGH",
            context={"shadowId": stored["shadowId"]},
        )

    return JSONResponse(
        status_code=202,
        content={
            "accepted": True,
            "duplicate": False,
            "published": published,
            "confirmationForwarded": confirmation_forwarded,
            "rtn": rtn_outcome,
            "correlationId": correlation_id,
            "shadowId": stored["shadowId"],
            "idempotencyKey": idempotency_key,
            "ledgerState": "PUBLISHED" if published else "CANONICALIZED",
            "note": "observation recorded in the shadow ledger; no primary ledger "
            "posting has occurred and no funds have moved",
        },
    )


def _emit_rtn_evidence(
    canonical: Dict[str, Any],
    raw: Any,
    correlation_id: str,
) -> Dict[str, Any]:
    """Classify an accepted FNB observation and, when it is evidence, emit the
    typed RTN envelope to universal-settlement.

    The canonical observation carries ``direction`` (CREDIT = beneficiary-side
    credit = terminal credit evidence; DEBIT = debit advice) and ``bankState``
    (intermediate tokens like PDNG/ACCP). Classification is observational: an
    UNCLASSIFIABLE event produces no callback; a failed callback is counted and
    returned as FAILED — never reported as delivered.
    """
    observed = {
        "canonical": canonical,
        "raw": raw,
        "status": canonical.get("bankState"),
        "entry": {"direction": canonical.get("direction")},
    }
    rtn_class, basis = rtn.classify_event(observed)
    by_class = _rtn_state["byClass"]
    by_class[rtn_class] = by_class.get(rtn_class, 0) + 1
    envelope = rtn.build_evidence_envelope(
        observed,
        rtn_class,
        basis,
        _config.bank_id,
        _config.bank_id.lower(),
        _config.bank_swift,
        _config.bank_agent_node_id,
        correlation_id,
    )
    outcome: Dict[str, Any] = {
        "rtnClass": rtn_class,
        "classificationBasis": basis,
        "instructionId": (
            envelope["instructionId"]
            or envelope["endToEndId"]
            or envelope["uetr"]
            or None
        ),
        "callback": "SKIPPED_NOT_EVIDENCE",
    }
    if rtn_class not in rtn.EVIDENCE_CLASSES:
        return outcome
    if not _config.rtn_callback_enabled or not _config.universal_settlement_url:
        outcome["callback"] = "DISABLED"
        return outcome
    try:
        result = rtn.post_rtn_evidence(
            _config.universal_settlement_url,
            _config.rtn_evidence_path,
            envelope,
            secret=_config.ici_webhook_secret,
            token=_config.rtn_callback_token,
        )
    except Exception as exc:  # noqa: BLE001
        _rtn_state["callbacksFailed"] += 1
        _rtn_state["lastCallbackError"] = f"{type(exc).__name__}: {exc}"
        _log(correlation_id, "HIGH", "rtn callback failed", error=str(exc))
        outcome["callback"] = "FAILED"
        outcome["callbackError"] = str(exc)
        return outcome
    _rtn_state["lastCallbackAt"] = datetime.now(timezone.utc).isoformat()
    if result["httpStatus"] in (200, 201, 202):
        _rtn_state["callbacksOk"] += 1
        outcome["callback"] = "DELIVERED"
        outcome["callbackStatus"] = result["httpStatus"]
    else:
        _rtn_state["callbacksFailed"] += 1
        _rtn_state["lastCallbackError"] = (
            f"http {result['httpStatus']}: {result['callbackResponse'][:200]}"
        )
        _log(
            correlation_id,
            "HIGH",
            "rtn callback refused",
            status=result["httpStatus"],
            response=result["callbackResponse"][:200],
        )
        outcome["callback"] = "FAILED"
        outcome["callbackStatus"] = result["httpStatus"]
        outcome["callbackResponse"] = result["callbackResponse"][:300]

    # Early ACK — a second, distinctly-typed envelope when the observation is
    # beneficiary-side acceptance-for-settlement. Drives escrow release ahead
    # of posting; CREDIT_EVIDENCE remains the finality trigger.
    acked, ack_basis = rtn.detect_early_ack(observed)
    if acked:
        outcome["earlyAck"] = (
            "DISABLED" if not _config.rtn_early_ack_enabled else "PENDING"
        )
        if _config.rtn_early_ack_enabled:
            ack_env = rtn.build_early_ack_envelope(
                observed,
                ack_basis,
                _config.bank_id,
                _config.bank_id.lower(),
                _config.bank_swift,
                _config.bank_agent_node_id,
                correlation_id,
            )
            try:
                ack_result = rtn.post_rtn_evidence(
                    _config.universal_settlement_url,
                    _config.rtn_evidence_path,
                    ack_env,
                    secret=_config.ici_webhook_secret,
                    token=_config.rtn_callback_token,
                )
            except Exception as exc:  # noqa: BLE001
                _rtn_state["earlyAcksFailed"] += 1
                _rtn_state["lastCallbackError"] = (
                    f"early-ack {type(exc).__name__}: {exc}"
                )
                _log(
                    correlation_id,
                    "HIGH",
                    "rtn early-ack callback failed",
                    error=str(exc),
                )
                outcome["earlyAck"] = "FAILED"
                outcome["earlyAckError"] = str(exc)
                return outcome
            _rtn_state["lastCallbackAt"] = datetime.now(timezone.utc).isoformat()
            if ack_result["httpStatus"] in (200, 201, 202):
                _rtn_state["earlyAcksEmitted"] += 1
                outcome["earlyAck"] = "DELIVERED"
            else:
                _rtn_state["earlyAcksFailed"] += 1
                _rtn_state["lastCallbackError"] = (
                    f"early-ack http {ack_result['httpStatus']}: "
                    f"{ack_result['callbackResponse'][:200]}"
                )
                outcome["earlyAck"] = "REJECTED"
                outcome["earlyAckHttpStatus"] = ack_result["httpStatus"]
    return outcome


def _forward_to_inward_confirmation(
    canonical: Dict[str, Any],
    raw: Any,
    *,
    correlation_id: str,
) -> Optional[bool]:
    """Forward an accepted bank event to the inward-confirmation-ingestor.

    Presents the event as a normalised BANK_API statement (one entry) so the
    confirmation/payment-matching layer sees the same observation the shadow
    ledger just stored. HMAC-signed with ICI_WEBHOOK_SECRET.

    Returns True on a 2xx, False on a refused/failed forward, None when
    forwarding is not configured. Never raises and never fabricates fields:
    an event without an accountId cannot form a statement entry and is skipped.
    """
    url = _config.inward_confirmation_url
    secret = _config.ici_webhook_secret
    if not url or not secret:
        return None

    account = canonical.get("accountId")
    if not account:
        _log(
            correlation_id,
            "HIGH",
            "ledger event has no accountId; confirmation forward skipped",
        )
        return False

    reference = (
        canonical.get("bankTransactionId")
        or canonical.get("endToEndId")
        or correlation_id
    )
    doc = {
        "account": account,
        "statementReference": reference,
        "bankName": _config.bank_name,
        "swift": _config.bank_swift,
        "currency": canonical["currency"],
        "entries": [
            {
                # Bank-stated amount verbatim (the ingestor caps at 4dp and
                # refuses rather than rounds — canonical 6dp normalisation
                # would be rejected, and the bank's literal value is the
                # better provenance either way).
                "amount": (
                    raw.get("amount")
                    if isinstance(raw, dict) and raw.get("amount") is not None
                    else canonical["amount"]
                ),
                "creditDebit": "CRDT" if canonical["direction"] == "CREDIT" else "DBIT",
                "valueDate": canonical.get("valueDate"),
                "accountOwnerReference": canonical.get("endToEndId"),
                "accountServicerReference": canonical.get("bankTransactionId"),
                "narrative": canonical.get("externalReference")
                or canonical.get("uetr"),
            }
        ],
        # upstreamPayload must be a string — the ingestor hashes it verbatim;
        # a dict crashes its provenance hash (500). Serialise the raw event.
        "upstreamPayload": (
            raw
            if isinstance(raw, str)
            else json.dumps(raw, separators=(",", ":"), sort_keys=True)
        ),
    }
    body = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    try:
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-Kore-Signature": f"sha256={signature}",
                "X-Correlation-Id": correlation_id,
            },
        )
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            raise urllib.error.URLError("ingestor URL must be http(s)")
        # Scheme checked above; only http(s) reaches urlopen.
        with urllib.request.urlopen(  # nosec B310
            request, timeout=_config.timeout_s
        ) as resp:
            ok = 200 <= resp.status < 300
            if not ok:
                _log(
                    correlation_id,
                    "HIGH",
                    "inward-confirmation-ingestor refused forwarded event",
                    status=resp.status,
                )
            return ok
    except (OSError, urllib.error.URLError) as exc:
        _log(
            correlation_id,
            "HIGH",
            "inward-confirmation-ingestor unreachable; forward failed",
            error=str(exc),
        )
        return False


@app.exception_handler(ConfigurationError)
def _configuration_error(request: Request, exc: ConfigurationError) -> JSONResponse:
    correlation_id = str(uuid.uuid4())
    _publisher.publish_error(
        correlation_id=correlation_id,
        error_code=_ec("NODE_MISCONFIGURED"),
        message=str(exc),
        severity="CRITICAL",
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "configuration",
            "detail": str(exc),
            "correlationId": correlation_id,
        },
    )

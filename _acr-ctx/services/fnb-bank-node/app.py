"""FNB bank-facing Agent.Node — the KoreNet-operated peer of the FNB channel.

SCOPE, STATED PLAINLY
---------------------
This is KoreNet software running on KoreNet infrastructure. It is NOT software
running inside First National Bank, and nothing here should be read as evidence
that FNB operates a KoreNet node. FNB will not host our code; what a bank
integration actually consists of is:

  * an outbound peer descriptor — the bank's endpoint coordinates, protocol and
    credential references, held in one governed place; and
  * an inbound terminator — the endpoint FNB calls back into, which authenticates
    the caller, verifies payload integrity, and hands the event to the KoreNet
    FNB Agent.Node.

This service is both of those. Calling it the "bank-facing node" describes which
side of the channel it terminates, not who owns it.

FAIL-CLOSED POSTURE
-------------------
Without FNB-issued credentials the node runs, serves /health, reports
CREDENTIAL_PENDING or ENDPOINT_PENDING on /readiness, and REFUSES every inbound
callback with 503. It never accepts an unauthenticated bank event, and it never
fabricates a peer descriptor for coordinates FNB has not supplied.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import Body, FastAPI, Header, Request  # noqa: E402
from fastapi.responses import JSONResponse, PlainTextResponse  # noqa: E402
from peer import (  # noqa: E402
    BankPeerConfig,
    InboundAuthError,
    PeerDescriptorIncomplete,
    UnsafePeerUrlError,
    load_peer_config,
    validate_http_url,
)

VERSION = "1.0.0"
SERVICE = "fnb-bank-node"

# Opener carrying ONLY the HTTP/HTTPS handlers. The default global opener also
# honours file://, ftp:// and data://, so a URL reaching urlopen could be made to
# read a local path. Restricting the handler set means an unexpected scheme fails
# to open rather than succeeding against the wrong resource.
_OPENER = urllib.request.build_opener(
    urllib.request.HTTPHandler,
    urllib.request.HTTPSHandler,
)

app = FastAPI(title="KoreNet FNB Bank-Facing Node", version=VERSION)
_config: BankPeerConfig = load_peer_config()
_started_at = datetime.now(timezone.utc)
_inbound_accepted = 0
_inbound_refused = 0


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


@app.get("/health")
@app.get("/health/live")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": SERVICE,
        "version": VERSION,
        "nodeId": _config.node_id,
        "environment": _config.environment,
        "operatedBy": "KoreNet (Kore Collective Pty Ltd)",
        "note": "bank-FACING node operated by KoreNet; not software hosted by FNB",
        "startedAt": _started_at.isoformat(),
    }


@app.get("/health/ready")
@app.get("/readyz")
def ready(x_correlation_id: Optional[str] = Header(default=None)) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    gaps = _config.unmet_requirements()
    state = _config.state()
    # The node is SERVING (200) whenever it can do its local job. It reports the
    # credential gap in the body rather than failing the probe, because a
    # credential-pending node still has to answer /readiness and be inspectable.
    return JSONResponse(
        status_code=200 if _config.locally_operable else 503,
        content={
            "status": "ready" if not gaps else "degraded",
            "service": SERVICE,
            "state": state,
            "correlationId": correlation_id,
            "inboundAcceptingCallbacks": _config.inbound_ready,
            "unmetRequirements": gaps,
        },
    )


@app.get("/readiness")
@app.get("/api/v1/fnb/bank-node/readiness")
def readiness(x_correlation_id: Optional[str] = Header(default=None)) -> JSONResponse:
    correlation_id = _corr(x_correlation_id)
    return JSONResponse(
        status_code=200,
        content={
            "service": SERVICE,
            "mode": "READINESS_ONLY",
            "correlationId": correlation_id,
            "evaluatedAt": datetime.now(timezone.utc).isoformat(),
            "state": _config.state(),
            "peer": _config.public_descriptor(),
            "inboundAcceptingCallbacks": _config.inbound_ready,
            "unmetRequirements": _config.unmet_requirements(),
        },
    )


@app.get("/api/v1/fnb/bank-node/descriptor")
def descriptor() -> Dict[str, Any]:
    """The peer descriptor. References only — never a credential value.

    Raises rather than emitting a half-populated descriptor: a descriptor with
    invented coordinates is exactly the fabrication this integration must not
    produce.
    """
    return {
        "service": SERVICE,
        "version": VERSION,
        "operatedBy": "KoreNet (Kore Collective Pty Ltd)",
        "peer": _config.public_descriptor(),
        "state": _config.state(),
    }


@app.post("/api/v1/fnb/bank-node/handshake")
def handshake_responder(
    offer: Dict[str, Any] = Body(...),
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Relay a handshake offer to the KoreNet FNB Agent.Node and return its verdict."""
    correlation_id = _corr(x_correlation_id)
    try:
        body = json.dumps(offer).encode()
        request = urllib.request.Request(
            f"{_config.agent_node_url}/api/v1/fnb/agent/handshake",
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            },
            method="POST",
        )
        with _OPENER.open(request, timeout=_config.timeout_s) as response:
            return JSONResponse(
                status_code=response.status,
                content=json.loads(response.read().decode()),
            )
    except urllib.error.HTTPError as exc:
        return JSONResponse(
            status_code=exc.code, content=json.loads(exc.read().decode() or "{}")
        )
    except OSError as exc:
        _log(
            correlation_id,
            "HIGH",
            "agent node unreachable for handshake",
            error=str(exc),
        )
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": f"KoreNet FNB Agent.Node unreachable: {exc}",
            },
        )


@app.post("/api/v1/fnb/bank-node/callback")
async def inbound_callback(
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
    x_fnb_signature: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Terminate an FNB-originated callback and hand it to the Agent.Node.

    REFUSES unless the inbound channel is actually provisioned. Accepting an
    unauthenticated "bank event" would let anyone who can reach this pod inject
    a transaction into the shadow ledger.
    """
    global _inbound_accepted, _inbound_refused
    correlation_id = _corr(x_correlation_id)
    body = await request.body()

    if not _config.inbound_ready:
        _inbound_refused += 1
        _log(
            correlation_id,
            "MEDIUM",
            "inbound callback refused: channel not provisioned",
            unmet=_config.unmet_requirements(),
        )
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": "inbound FNB channel is not provisioned; no callback secret has "
                "been issued, so caller authenticity cannot be established",
                "state": _config.state(),
                "unmetRequirements": _config.unmet_requirements(),
            },
        )

    try:
        _verify_signature(body, x_fnb_signature)
    except InboundAuthError as exc:
        _inbound_refused += 1
        _log(
            correlation_id,
            "HIGH",
            "inbound callback signature rejected",
            reason=str(exc),
        )
        return JSONResponse(
            status_code=401,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": str(exc),
            },
        )

    try:
        forward = urllib.request.Request(
            f"{_config.agent_node_url}/api/v1/fnb/agent/ledger-event",
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
                "X-Causation-Id": correlation_id,
            },
            method="POST",
        )
        with _OPENER.open(forward, timeout=_config.timeout_s) as response:
            payload = json.loads(response.read().decode())
            _inbound_accepted += 1
            return JSONResponse(status_code=response.status, content=payload)
    except urllib.error.HTTPError as exc:
        _inbound_refused += 1
        return JSONResponse(
            status_code=exc.code, content=json.loads(exc.read().decode() or "{}")
        )
    except OSError as exc:
        _inbound_refused += 1
        _log(
            correlation_id,
            "CRITICAL",
            "agent node unreachable; bank event NOT stored",
            error=str(exc),
        )
        # 503 with an explicit "not stored" so FNB retries. Returning 200 here
        # would tell the bank we hold an event we have dropped.
        return JSONResponse(
            status_code=503,
            content={
                "accepted": False,
                "correlationId": correlation_id,
                "reason": f"KoreNet FNB Agent.Node unreachable: {exc}; the event was NOT "
                "stored — please retry",
            },
        )


def _verify_signature(body: bytes, signature: Optional[str]) -> None:
    """Constant-time HMAC verification of an FNB-originated callback."""
    if not signature:
        raise InboundAuthError("callback signature header absent")
    secret = _config.callback_secret
    if not secret:
        raise InboundAuthError("no callback secret provisioned")
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    presented = signature.strip().lower().removeprefix("sha256=")
    if not hmac.compare_digest(expected, presented):
        raise InboundAuthError("callback signature does not match")


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    lines = [
        "# HELP fnb_bank_node_up Bank-facing node is serving.",
        "# TYPE fnb_bank_node_up gauge",
        f'fnb_bank_node_up{{node="{_config.node_id}",environment="{_config.environment}"}} 1',
        "# HELP fnb_bank_node_inbound_ready Inbound FNB callback channel is provisioned.",
        "# TYPE fnb_bank_node_inbound_ready gauge",
        f"fnb_bank_node_inbound_ready {1 if _config.inbound_ready else 0}",
        "# HELP fnb_bank_node_inbound_total Inbound callbacks by outcome.",
        "# TYPE fnb_bank_node_inbound_total counter",
        f'fnb_bank_node_inbound_total{{outcome="accepted"}} {_inbound_accepted}',
        f'fnb_bank_node_inbound_total{{outcome="refused"}} {_inbound_refused}',
    ]
    return PlainTextResponse(
        "\n".join(lines) + "\n", media_type="text/plain; version=0.0.4"
    )

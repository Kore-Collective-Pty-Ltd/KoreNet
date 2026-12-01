"""Standard Bank sovereign edge — transparent egress relay (FastAPI).

Exists for exactly one reason: Standard Bank's edge admits traffic only from the
allowlisted KoreNet topology egress (the banks-cluster southafricanorth source
IP documented in the 2026-11-08 H2H enablement pack). KoreNet.API runs in the
main cluster, whose egress the bank does not know — so bank-bound calls are
posted here and this relay forwards them byte-for-byte with the trusted egress
identity.

DOCTRINE — conduit, never a simulator (mirrors services/fnb-edge):
  * never fabricates a response: anything it returns came from the bank or is
    an explicit transport error
  * never retries a received response; never retries payment traffic at all
  * asserts no evidence semantics — upstream answers are bank-side transport
    attestations at most; evidence classification happens downstream
  * money-movement authorisation is upstream (gated runbook); the edge only
    carries an already-authorised call

Ingress discipline: every forwarded request must carry X-KoreNet-AP-Number —
the topology identity header KoreNet.API attaches to every bank-bound call.
Requests without it are refused before any upstream contact. This is not a
general-purpose open proxy and must never become one.
"""

from __future__ import annotations

import os
import time
import uuid
from typing import Optional

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

VERSION = "1.0.0"
SERVICE = "sb-edge"

# The only upstream this relay will ever talk to. Hardcoded deliberately:
# the bank hostname comes from the bank, not from caller input — a caller
# choosing the upstream would make this an open proxy.
UPSTREAM_BASE = os.environ.get(
    "SB_EDGE_UPSTREAM_BASE", "https://openbanking.standardbank.co.za"
).rstrip("/")

TIMEOUT = float(os.environ.get("SB_EDGE_TIMEOUT_SECONDS", "30"))

app = FastAPI(title=SERVICE, version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}


def _utcnow() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


@app.get("/health")
async def health() -> dict:
    return {"status": "healthy", "service": SERVICE, "version": VERSION, "upstream": UPSTREAM_BASE, "at": _utcnow()}


@app.get("/readyz")
async def readyz() -> dict:
    # Conduit readiness: process is up. Credential absence must never take the
    # module offline — failures are reported at the request boundary (200 here).
    return {"status": "ready", "service": SERVICE, "at": _utcnow()}


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
async def relay(path: str, request: Request) -> Response:
    correlation_id = request.headers.get("x-request-id") or str(uuid.uuid4())

    if not request.headers.get("x-korenet-ap-number"):
        return JSONResponse(
            status_code=403,
            content={
                "error": "refused — X-KoreNet-AP-Number topology identity header absent; "
                         "this relay carries KoreNet.API bank-bound calls only",
                "correlationId": correlation_id,
                "upstreamContacted": False,
            },
        )

    target = f"{UPSTREAM_BASE}/{path}"
    if request.url.query:
        target += f"?{request.url.query}"

    body = await request.body()
    fwd_headers = {
        k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP
    }

    started = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
            upstream = await client.request(
                request.method, target, content=body, headers=fwd_headers
            )
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=502,
            content={
                "error": f"upstream transport failure: {type(exc).__name__}: {exc}",
                "correlationId": correlation_id,
                "upstreamContacted": False,
                "at": _utcnow(),
            },
        )

    elapsed_ms = int((time.monotonic() - started) * 1000)
    resp_headers = {
        k: v for k, v in upstream.headers.items() if k.lower() not in HOP_BY_HOP
    }
    resp_headers["x-sb-edge-relay"] = SERVICE + "/" + VERSION
    resp_headers["x-sb-edge-elapsed-ms"] = str(elapsed_ms)
    resp_headers["x-correlation-id"] = correlation_id
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=resp_headers,
    )

"""
HTTP surface for the multi-bank node.

The bank is a path parameter rather than baked into the route, so one deployment
serves every registered bank. ``bank_profiles`` is the registry, which keeps the
node and the ledger from drifting apart about which banks exist.

Two things are deliberate:

- The callback handler reads the RAW body. The HMAC covers the bytes the bank
  sent, so re-serialising a parsed model before verifying would compare a
  signature against something the bank never signed.
- Authentication and posting are separate. The node answers about authenticity;
  it only posts when a ledger sink has been configured, and says so in readiness
  when one has not. A node that accepted callbacks and quietly discarded them
  would look healthy while losing postings.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

from bank_node import BankNode
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse, PlainTextResponse

logger = logging.getLogger("bank-node")

try:  # The registry is the source of truth; the node must not invent banks.
    from korenet_infrastructure.banking_rails.bank_profiles import registered_bics
except ImportError:  # pragma: no cover - exercised only in a broken image
    registered_bics = None  # type: ignore[assignment]

app = FastAPI(title="KoreNet multi-bank node", version="1.0.0")

_node: Optional[BankNode] = None
_registry_error = ""

if registered_bics is None:
    _registry_error = (
        "bank_profiles is not importable; the node cannot tell which banks are "
        "registered and will not accept callbacks"
    )
else:
    _node = BankNode(registered_bics=registered_bics())


def _ledger_configured() -> bool:
    """A sink must be named explicitly. Posting is never assumed."""
    return bool(os.environ.get("BANK_NODE_LEDGER_SINK", "").strip())


# Loud at import: an unset sink means authenticated callbacks are ACCEPTED but
# never posted. Readiness reports it, but a startup log line is the signal an
# operator/alert actually sees first. (GAP-019)
if not _ledger_configured():
    logger.warning(
        "BANK_NODE_LEDGER_SINK is not set — authenticated callbacks will be "
        "accepted but NOT posted to a ledger (postingDeferred=true)"
    )


@app.get("/health")
@app.get("/health/live")
def health() -> Dict[str, Any]:
    return {"status": "ok"}


@app.get("/health/ready")
@app.get("/readyz")
def ready() -> JSONResponse:
    if _node is None:
        return JSONResponse(
            status_code=503, content={"ready": False, "reason": _registry_error}
        )
    return JSONResponse(
        status_code=200,
        content={
            "ready": True,
            "registeredBanks": len(registered_bics()),
            "ledgerSinkConfigured": _ledger_configured(),
        },
    )


@app.get("/api/v1/banks/{bic}/readiness")
def bank_readiness(bic: str) -> JSONResponse:
    """Per-bank readiness, so an unprovisioned channel is visible before a bank calls."""
    if _node is None:
        return JSONResponse(
            status_code=503, content={"ready": False, "reason": _registry_error}
        )
    normalised = bic.upper()
    if not _node.is_registered(normalised):
        return JSONResponse(
            status_code=404,
            content={
                "ready": False,
                "bic": normalised,
                "reason": "no registered profile",
            },
        )
    channel = _node.channel(normalised)
    return JSONResponse(
        status_code=200 if channel.inbound_ready else 503,
        content={
            "ready": channel.inbound_ready,
            "bic": normalised,
            "unmetRequirements": channel.unmet_requirements(),
        },
    )


@app.post("/api/v1/banks/{bic}/callback")
async def callback(
    bic: str,
    request: Request,
    x_kore_signature: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    if _node is None:
        return JSONResponse(
            status_code=503, content={"accepted": False, "reason": _registry_error}
        )

    # Raw bytes: the HMAC covers what the bank sent, not a re-serialisation of it.
    body = await request.body()
    outcome = _node.handle_callback(
        bic=bic,
        body=body,
        signature=x_kore_signature,
        correlation_id=x_correlation_id or "",
    )
    payload = outcome.to_dict()
    if outcome.accepted:
        # Say plainly that authentication is not posting.
        payload["posted"] = False
        payload["postingDeferred"] = not _ledger_configured()
    return JSONResponse(status_code=outcome.status_code, content=payload)


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    accepted = _node.accepted if _node else 0
    refused = _node.refused if _node else 0
    return PlainTextResponse(
        "# TYPE bank_node_callbacks_total counter\n"
        f'bank_node_callbacks_total{{outcome="accepted"}} {accepted}\n'
        f'bank_node_callbacks_total{{outcome="refused"}} {refused}\n'
    )

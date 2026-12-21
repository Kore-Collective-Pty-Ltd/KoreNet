"""dispatch-replay — re-fires memberNodeDispatch for already-settled crossings.

For each leg: POST /api/v1/bank/event on the fromBank node (DBIT statement
entry) and the toBank node (CRDT statement entry). The agent node applies its
pairing guard, signs with its own ICI key, and forwards the statement to the
inward-confirmation-ingestor — the same path settle-time dispatch takes.

POST /replay {"legs": [...]}  — replay an explicit leg list
POST /replay/manifest         — replay the baked-in manifest (env REPLAY_MANIFEST)
GET  /healthz
"""
import json
import os
import uuid
from typing import Any, Dict, List, Optional

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="dispatch-replay")

# bank -> agent-node service (cluster-local). Overridable via env BANK_NODE_MAP.
DEFAULT_NODE_MAP = {
    "investec": "http://investec-agent-node.korenet.svc.cluster.local:8080",
    "fnb": "http://fnb-bank-agent-node.korenet.svc.cluster.local:8080",
    "capitec": "http://capitec-agent-node.korenet.svc.cluster.local:8080",
    "standardbank": "http://standardbank-agent-node.korenet.svc.cluster.local:8080",
    "deutsche-bank": "http://deutsche-bank-agent-node.korenet.svc.cluster.local:8080",
}
BANK_NODE_MAP = json.loads(os.environ.get("BANK_NODE_MAP", "{}")) or DEFAULT_NODE_MAP
REPLAY_MANIFEST = json.loads(os.environ.get("REPLAY_MANIFEST", "[]"))
EVENT_PATH = "/api/v1/bank/event"
TIMEOUT = float(os.environ.get("REPLAY_TIMEOUT_S", "30"))


def _dec(amount) -> str:
    """Exact decimal string — ICI rejects floats/imprecise amounts."""
    a = float(amount)
    return f"{a:.2f}" if a != int(a) else f"{int(a)}.00"


def _statement(leg: Dict[str, Any], side: str) -> Dict[str, Any]:
    """Build the flat event the agent node's build_statement_doc canonicalises.

    forward.build_statement_doc reads account/amount/currency/direction/
    reference/statementReference from the flat event (or canonical/entry
    sub-objects) and emits exactly one statement entry. direction=DEBIT maps
    to DBIT on the sender's account; CREDIT maps to CRDT on the beneficiary's.
    messageType stays outside _INSTRUCTION_EVENT_TYPES so the entry lands as a
    real movement, not an INSTRUCTION_ECHO.
    """
    debit = side == "debit"
    account = leg["fromAccount"] if debit else leg["counterpartyAccount"]
    direction = "DEBIT" if debit else "CREDIT"
    cid = leg["crossingId"]
    return {
        "messageType": "SETTLEMENT_CONFIRM",
        "account": str(account),
        "amount": _dec(leg["amount"]),
        "currency": leg["currency"],
        "direction": direction,
        "valueDate": leg.get("valueDate", "2026-11-30"),
        "reference": leg.get("settlementRef", cid),
        "instructionId": f"REPLAY-{cid}-{direction.lower()}",
        "endToEndId": f"REPLAY-{cid}-{direction.lower()}",
        "statementReference": f"REPLAY-{cid}-{direction}",
        "statementId": f"REPLAY-{cid}-{direction}",
        "uetr": leg.get("uetr", f"replay-{cid.lower()}-{direction.lower()}"),
        "narrative": (
            f"Node-desk crossing {cid} replay — {leg.get('reference','')} — "
            f"{leg.get('counterpartyName','')}"
        )[:200],
        "crossingId": cid,
        "replay": True,
        "replayReason": leg.get("replayReason", "redispatch after posting outage"),
        "counterpartyAccount": str(leg["counterpartyAccount"]),
        "counterpartyName": leg.get("counterpartyName", ""),
        "fromBank": leg["fromBank"],
        "toBank": leg["toBank"],
    }


async def _post_event(client: httpx.AsyncClient, node_url: str, event: dict,
                      correlation_id: str) -> Dict[str, Any]:
    url = node_url.rstrip("/") + EVENT_PATH
    try:
        r = await client.post(
            url,
            json=event,
            headers={
                "X-KoreNet-Message-Class": "PAYMENT",
                "X-Correlation-Id": correlation_id,
                "Content-Type": "application/json",
            },
        )
        body = r.text[:300]
        try:
            body = r.json()
        except Exception:
            pass
        return {"node": node_url, "http": r.status_code,
                "ok": r.status_code in (200, 201), "response": body}
    except Exception as exc:  # noqa: BLE001
        return {"node": node_url, "http": None, "ok": False,
                "response": f"{type(exc).__name__}: {exc}"}


def _node_map_errors() -> List[str]:
    """Validate the one dependency this service cannot function without: the
    bank -> agent-node map. Every leg it replays is dispatched to a URL from
    this map, so a malformed or empty map means the service answers 200 while
    being able to replay nothing."""
    errors = []
    if not isinstance(BANK_NODE_MAP, dict) or not BANK_NODE_MAP:
        errors.append("BANK_NODE_MAP empty or not a mapping")
        return errors
    for bank, url in BANK_NODE_MAP.items():
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            errors.append(f"node url for {bank} is not a valid http(s) URL")
    for leg in REPLAY_MANIFEST:
        for key in ("fromBank", "toBank"):
            bank = leg.get(key)
            if bank and bank not in BANK_NODE_MAP:
                errors.append(f"manifest leg {leg.get('crossingId')} references unmapped bank {bank}")
    return errors


@app.get("/healthz")
async def healthz():
    # Honest probe: replay depends entirely on its node map and manifest
    # coherence. Report 503 when the configuration it dispatches from is
    # broken — a 200 here must mean the service can actually replay.
    errors = _node_map_errors()
    if errors:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "service": "dispatch-replay", "errors": errors},
        )
    return {"status": "ok", "service": "dispatch-replay",
            "manifestLegs": len(REPLAY_MANIFEST)}


async def _replay(legs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    results = []
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        for leg in legs:
            cid = leg["crossingId"]
            out = {"crossingId": cid, "sides": {}}
            for side, bank in (("debit", leg["fromBank"]), ("credit", leg["toBank"])):
                node = BANK_NODE_MAP.get(bank)
                if not node:
                    out["sides"][side] = {"ok": False, "response": f"no node map for {bank}"}
                    continue
                out["sides"][side] = await _post_event(
                    client, node, _statement(leg, side), f"replay-{cid}-{side}-{uuid.uuid4().hex[:8]}"
                )
            results.append(out)
    return results


@app.post("/replay")
async def replay(request: Request):
    body = await request.json()
    legs = body.get("legs") or []
    if not legs:
        return JSONResponse({"error": "legs[] required"}, status_code=422)
    return {"replayed": len(legs), "results": await _replay(legs)}


@app.post("/replay/manifest")
async def replay_manifest():
    if not REPLAY_MANIFEST:
        return JSONResponse({"error": "REPLAY_MANIFEST empty"}, status_code=422)
    return {"replayed": len(REPLAY_MANIFEST), "results": await _replay(REPLAY_MANIFEST)}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

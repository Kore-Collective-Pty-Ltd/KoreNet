"""KoreNet Postman — NOMFC postbox delivery for banks off Universal Settlement.

For banks with no bank-agent node (or banks whose corridor requires file-style
delivery) the postman is the courier: it takes a payment instruction envelope
and deposits it into the bank's NOMFC postbox — ``kv-nomfc-<bic>`` — where the
bank's agreed channel picks it up.

Two input paths:

1. Push: POST /api/v1/postman/deliver — an instruction envelope (same shape the
   rail-events bus carries) is delivered to the creditor BIC's postbox.
2. Pull: if MSSQL_CONNECTION_STRING is configured, a poll loop claims
   ``payments.payment_instructions`` rows whose ``clearing_rail`` is
   'NOMFC_POSTBOX' (or 'NOMFC') in DISPATCHED state and delivers each.

Evidence doctrine: a drop is reported as RTN STATUS_UPDATE
(``DELIVERED_TO_POSTBOX``) — delivery evidence only. It is never posting
acceptance, never beneficiary credit; those must still arrive via the bank's
own RTN path. A failed postbox write is surfaced as failure, never as
delivered.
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
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from postman import __version__  # noqa: E402
from postman import kv, rtn  # noqa: E402
from postman.config import PostmanConfig, load_config, vault_name_for  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("postman")

SERVICE = "postman"
_config: Optional[PostmanConfig] = None


def _cfg() -> PostmanConfig:
    global _config
    if _config is None:
        _config = load_config()
    return _config


class _State:
    def __init__(self) -> None:
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.deliveries_ok = 0
        self.deliveries_replayed = 0
        self.deliveries_failed = 0
        self.rtn_ok = 0
        self.rtn_failed = 0
        self.rtn_early_acks = 0
        self.rtn_early_acks_failed = 0
        self.last_error: Optional[str] = None
        self.last_delivery_at: Optional[str] = None


_state = _State()
app = FastAPI(title="KoreNet Postman", version=__version__)


def _creditor_bic(envelope: Dict[str, Any]) -> str:
    cred = (
        envelope.get("creditor") if isinstance(envelope.get("creditor"), dict) else {}
    )
    for v in (
        envelope.get("bankBic"),
        envelope.get("creditorBic"),
        envelope.get("beneficiaryBic"),
        envelope.get("swiftBic"),
        cred.get("bic"),
    ):
        if v:
            return str(v).strip().upper()
    return ""


def _instruction_id(envelope: Dict[str, Any]) -> str:
    for k in ("instructionId", "instruction_id", "endToEndId", "transferId"):
        v = envelope.get(k)
        if v:
            return str(v)
    return f"postman-{uuid.uuid4()}"


async def _deliver(envelope: Dict[str, Any]) -> Dict[str, Any]:
    cfg = _cfg()
    bic = _creditor_bic(envelope)
    if not bic:
        return {"delivered": False, "error": "envelope carries no creditor bank BIC"}
    if cfg.postbox_bics and bic not in cfg.postbox_bics:
        return {
            "delivered": False,
            "error": f"BIC {bic} is not in this postman's POSTBOX_BICS scope",
        }

    vault = vault_name_for(cfg, bic)
    instruction_id = _instruction_id(envelope)
    correlation_id = str(envelope.get("correlationId") or uuid.uuid4())

    record = kv.deliver_to_postbox(vault, instruction_id, envelope)
    record["bic"] = bic
    record["instructionId"] = instruction_id
    record["correlationId"] = correlation_id

    if cfg.rtn_callback_enabled and not record.get("idempotentReplay"):
        try:
            evidence = rtn.build_delivery_envelope(
                envelope, vault, record["secretName"], record["digest"], correlation_id
            )
            result = rtn.post_rtn_evidence(
                cfg.universal_settlement_url, cfg.rtn_evidence_path, evidence
            )
            record["rtnCallback"] = result
            if 200 <= result["httpStatus"] < 300:
                _state.rtn_ok += 1
            else:
                _state.rtn_failed += 1
                record["rtnFailed"] = True
        except Exception as exc:  # surface, never hide
            _state.rtn_failed += 1
            record["rtnFailed"] = True
            record["rtnError"] = str(exc)
            logger.error("RTN callback failed for %s: %s", instruction_id, exc)

        # Early ACK — when the delivered envelope carries a beneficiary-side
        # acceptance-for-settlement status, emit the distinctly-typed
        # RTN_EARLY_ACK so the escrow oracle can release ahead of posting.
        # Postbox delivery alone never produces one; a failure is surfaced,
        # never faked.
        acked, ack_basis = rtn.detect_early_ack(envelope)
        if acked and cfg.rtn_early_ack_enabled:
            try:
                ack_env = rtn.build_early_ack_envelope(
                    envelope,
                    ack_basis,
                    vault,
                    record["secretName"],
                    record["digest"],
                    correlation_id,
                )
                ack_result = rtn.post_rtn_evidence(
                    cfg.universal_settlement_url, cfg.rtn_evidence_path, ack_env
                )
                record["earlyAckCallback"] = ack_result
                if 200 <= ack_result["httpStatus"] < 300:
                    _state.rtn_early_acks += 1
                else:
                    _state.rtn_early_acks_failed += 1
                    record["earlyAckFailed"] = True
            except Exception as exc:  # noqa: BLE001
                _state.rtn_early_acks_failed += 1
                record["earlyAckFailed"] = True
                record["earlyAckError"] = str(exc)
                logger.error(
                    "RTN early-ack callback failed for %s: %s", instruction_id, exc
                )

    _state.last_delivery_at = datetime.now(timezone.utc).isoformat()
    return record


@app.get("/health")
@app.get("/healthz")
@app.get("/ready")
async def health() -> Dict[str, Any]:
    try:
        cfg = _cfg()
    except Exception as exc:  # noqa: BLE001 — readiness must report, not crash
        return JSONResponse(
            {"status": "not_ready", "service": SERVICE, "reason": str(exc)},
            status_code=503,
        )
    return {
        "status": "ok",
        "service": SERVICE,
        "version": __version__,
        "pullMode": bool(cfg.mssql_connection),
    }


@app.get("/status")
async def status() -> Dict[str, Any]:
    cfg = _cfg()
    return {
        "service": SERVICE,
        "version": __version__,
        "startedAt": _state.started_at,
        "vaultPattern": cfg.vault_pattern,
        "postboxBics": list(cfg.postbox_bics) or "ALL",
        "pullMode": bool(cfg.mssql_connection),
        "deliveries": {
            "ok": _state.deliveries_ok,
            "idempotentReplays": _state.deliveries_replayed,
            "failed": _state.deliveries_failed,
            "lastDeliveryAt": _state.last_delivery_at,
        },
        "rtn": {
            "ok": _state.rtn_ok,
            "failed": _state.rtn_failed,
            "earlyAcksEmitted": _state.rtn_early_acks,
            "earlyAcksFailed": _state.rtn_early_acks_failed,
        },
        "lastError": _state.last_error,
    }


@app.post("/api/v1/postman/deliver")
async def deliver(request: Request) -> JSONResponse:
    try:
        envelope = await request.json()
    except Exception:
        return JSONResponse({"delivered": False, "error": "invalid JSON body"}, 400)

    try:
        record = await _deliver(envelope)
    except kv.PostboxConflict as exc:
        # Same instruction id, mutated payload — fail closed, never overwrite.
        _state.deliveries_failed += 1
        _state.last_error = str(exc)
        logger.error("postbox conflict refused: %s", exc)
        return JSONResponse({"delivered": False, "conflict": True, "error": str(exc)}, 409)
    except kv.PostboxUnavailable as exc:
        _state.deliveries_failed += 1
        _state.last_error = str(exc)
        logger.error("postbox delivery failed: %s", exc)
        return JSONResponse({"delivered": False, "error": str(exc)}, 502)

    if not record.get("delivered"):
        return JSONResponse(record, 400)

    if record.get("idempotentReplay"):
        _state.deliveries_replayed += 1
    else:
        _state.deliveries_ok += 1
    logger.info(
        "delivered instruction %s to %s (%s)",
        record["instructionId"],
        record["vault"],
        record["bic"],
    )
    return JSONResponse(record, 200)


# ── pull mode: claim NOMFC-tagged instructions from the instruction table ──


def _claim_batch(cfg: PostmanConfig, limit: int = 25) -> list:
    if not cfg.mssql_connection:
        return []
    import pyodbc

    rows = []
    with pyodbc.connect(cfg.mssql_connection) as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT TOP (?) instruction_id, creditor_bic, amount, currency,
                      debtor_account, creditor_account, creditor_name, uetr,
                      kore_id, correlation_id, end_to_end_id
               FROM payments.payment_instructions
               WHERE status = 'DISPATCHED'
                 AND clearing_rail IN ('NOMFC', 'NOMFC_POSTBOX')
               ORDER BY created_at""",
            (limit,),
        )
        cols = [c[0] for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    return rows


async def _poll_loop() -> None:
    cfg = _cfg()
    logger.info("postman pull-mode active: polling every %ss", cfg.poll_seconds)
    while True:
        try:
            for row in _claim_batch(cfg):
                envelope = {
                    "instructionId": row["instruction_id"],
                    "endToEndId": row.get("end_to_end_id") or row["instruction_id"],
                    "bankBic": row["creditor_bic"],
                    "amount": (
                        float(row["amount"]) if row["amount"] is not None else None
                    ),
                    "currency": row["currency"],
                    "uetr": row.get("uetr"),
                    "koreId": row.get("kore_id"),
                    "correlationId": row.get("correlation_id") or row["instruction_id"],
                    "creditor": {
                        "name": row.get("creditor_name"),
                        "account": row.get("creditor_account"),
                        "bic": row["creditor_bic"],
                    },
                    "debtor": {"account": row.get("debtor_account")},
                }
                try:
                    await _deliver(envelope)
                except kv.PostboxUnavailable as exc:
                    _state.deliveries_failed += 1
                    _state.last_error = str(exc)
                    logger.error("pull-mode delivery failed: %s", exc)
        except Exception as exc:
            _state.last_error = str(exc)
            logger.error("pull-mode cycle failed: %s", exc)
        await asyncio.sleep(cfg.poll_seconds)


@app.on_event("startup")
async def startup() -> None:
    cfg = _cfg()
    if cfg.mssql_connection:
        asyncio.create_task(_poll_loop())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

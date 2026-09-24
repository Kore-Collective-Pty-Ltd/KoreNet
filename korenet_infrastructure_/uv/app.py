"""
Universal Visibility (UV) Service — KoreNet Production
Provides omni-visibility of transaction status across rails, ledger, and UV sources.
Fail-closed: refuses to start without DATABASE_CONNECTION_STRING.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import asyncpg
import uvicorn
from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fail-gate: required configuration
# ---------------------------------------------------------------------------
DATABASE_CONNECTION_STRING = os.environ.get("DATABASE_CONNECTION_STRING") or \
                             os.environ.get("FABRIC_DB_CONNECTION_STRING") or \
                             os.environ.get("POSTGRES_CONNECTION_STRING")

if not DATABASE_CONNECTION_STRING:
    raise RuntimeError(
        "[UV-FATAL] DATABASE_CONNECTION_STRING is required. "
        "Refusing to start without real database connectivity. "
        "Set DATABASE_CONNECTION_STRING or FABRIC_DB_CONNECTION_STRING env var."
    )

LICK_HMAC_KEY_RAW = os.environ.get("LICK__HmacKey") or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
if not LICK_HMAC_KEY_RAW:
    raise RuntimeError(
        "[UV-FATAL] LICK__HmacKey is required (UNIVERSAL_LICK_HMAC_KEY). "
        "Refusing to start without HMAC key."
    )

NO_MOCKS = os.environ.get("NO_MOCKS", "true").lower() == "true"
PRODUCTION_MODE = os.environ.get("PRODUCTION_MODE", "true").lower() == "true"


def _resolve_hmac_key(raw: str) -> bytes:
    """Canonical LICK HMAC key resolution — must match MasterGenesisOrchestrator."""
    stripped = (raw or "").strip()
    if not stripped:
        raise RuntimeError("LICK_HMAC_KEY env var is required (fail-closed).")
    if stripped.startswith("0x"):
        return bytes.fromhex(stripped[2:])
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


LICK_HMAC_KEY: bytes = _resolve_hmac_key(LICK_HMAC_KEY_RAW)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="KoreNet UV — Universal Visibility",
    description="Omni-visibility of transaction status across rails, ledger, and UV sources",
    version="77.7.7",
)

_db_pool: Optional[asyncpg.Pool] = None


@app.on_event("startup")
async def startup() -> None:
    global _db_pool
    logger.info("[UV] Connecting to database...")
    _db_pool = await asyncpg.create_pool(DATABASE_CONNECTION_STRING, min_size=2, max_size=10)
    logger.info("[UV] Database pool established.")


@app.on_event("shutdown")
async def shutdown() -> None:
    if _db_pool:
        await _db_pool.close()


# ---------------------------------------------------------------------------
# HMAC signing
# ---------------------------------------------------------------------------

def _sign_payload(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    sig = hmac.new(LICK_HMAC_KEY, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return sig


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
async def health() -> JSONResponse:
    try:
        async with _db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        db_status = "ok"
    except Exception as e:
        db_status = f"error: {e}"
    return JSONResponse(
        content={
            "status": "healthy" if db_status == "ok" else "degraded",
            "service": "uv",
            "version": "77.7.7",
            "production_mode": PRODUCTION_MODE,
            "database": db_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        status_code=200 if db_status == "ok" else 503,
    )


# ---------------------------------------------------------------------------
# Transaction Visibility
# ---------------------------------------------------------------------------

class TransactionVisibility(BaseModel):
    uetr: str
    status: str
    rails_status: Optional[str]
    ledger_status: Optional[str]
    uv_status: Optional[str]
    amount: Optional[float]
    currency: Optional[str]
    sender_iban: Optional[str]
    receiver_iban: Optional[str]
    corridor: Optional[str]
    created_at: Optional[str]
    settled_at: Optional[str]
    evidence_hash: str
    hmac_signature: str


@app.get("/api/v1/uv/status/{uetr}", response_model=TransactionVisibility)
async def get_transaction_status(
    uetr: str = Path(..., description="UETR (Unique End-to-End Transaction Reference)")
) -> TransactionVisibility:
    """Get universal visibility status for a single UETR."""
    if not _db_pool:
        raise HTTPException(status_code=503, detail="Database not ready")

    async with _db_pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT
                t.uetr,
                t.status,
                t.rails_status,
                t.ledger_status,
                t.uv_status,
                t.amount,
                t.currency,
                t.sender_iban,
                t.receiver_iban,
                t.corridor,
                t.created_at,
                t.settled_at
            FROM uv_transaction_visibility t
            WHERE t.uetr = $1
            LIMIT 1
            """,
            uetr,
        )

    if not row:
        raise HTTPException(status_code=404, detail=f"UETR {uetr!r} not found in UV visibility store")

    payload: Dict[str, Any] = {
        "uetr": row["uetr"],
        "status": row["status"] or "UNKNOWN",
        "rails_status": row["rails_status"],
        "ledger_status": row["ledger_status"],
        "uv_status": row["uv_status"],
        "amount": float(row["amount"]) if row["amount"] is not None else None,
        "currency": row["currency"],
        "sender_iban": row["sender_iban"],
        "receiver_iban": row["receiver_iban"],
        "corridor": row["corridor"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "settled_at": row["settled_at"].isoformat() if row["settled_at"] else None,
    }

    canonical_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    evidence_hash = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()
    sig = _sign_payload(payload)

    return TransactionVisibility(
        **payload,
        evidence_hash=evidence_hash,
        hmac_signature=sig,
    )


@app.get("/api/v1/uv/transactions")
async def list_transactions(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None, description="Filter by status: PENDING, POSTED, SETTLED"),
    corridor: Optional[str] = Query(None, description="Filter by corridor"),
) -> JSONResponse:
    """List transactions visible in the UV store."""
    if not _db_pool:
        raise HTTPException(status_code=503, detail="Database not ready")

    conditions = []
    params: List[Any] = []
    idx = 1

    if status:
        conditions.append(f"status = ${idx}")
        params.append(status.upper())
        idx += 1
    if corridor:
        conditions.append(f"corridor = ${idx}")
        params.append(corridor)
        idx += 1

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    params.extend([limit, offset])

    async with _db_pool.acquire() as conn:
        rows = await conn.fetch(
            f"""
            SELECT uetr, status, rails_status, ledger_status, amount, currency,
                   corridor, created_at, settled_at
            FROM uv_transaction_visibility
            {where_clause}
            ORDER BY created_at DESC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *params,
        )

        total = await conn.fetchval(
            f"SELECT COUNT(*) FROM uv_transaction_visibility {where_clause}",
            *params[:-2] if params else [],
        )

    results = []
    for row in rows:
        results.append({
            "uetr": row["uetr"],
            "status": row["status"],
            "rails_status": row["rails_status"],
            "ledger_status": row["ledger_status"],
            "amount": float(row["amount"]) if row["amount"] is not None else None,
            "currency": row["currency"],
            "corridor": row["corridor"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "settled_at": row["settled_at"].isoformat() if row["settled_at"] else None,
        })

    return JSONResponse(
        content={
            "transactions": results,
            "total": total,
            "limit": limit,
            "offset": offset,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/api/v1/uv/visibility")
async def get_visibility_summary() -> JSONResponse:
    """Summary of transaction visibility across all sources."""
    if not _db_pool:
        raise HTTPException(status_code=503, detail="Database not ready")

    async with _db_pool.acquire() as conn:
        summary = await conn.fetch(
            """
            SELECT
                status,
                COUNT(*) AS count,
                SUM(amount) AS total_amount,
                MAX(created_at) AS latest
            FROM uv_transaction_visibility
            GROUP BY status
            ORDER BY count DESC
            """
        )

        diverged = await conn.fetchval(
            """
            SELECT COUNT(*) FROM uv_transaction_visibility
            WHERE rails_status IS DISTINCT FROM ledger_status
              AND rails_status IS NOT NULL
              AND ledger_status IS NOT NULL
            """
        )

    payload = {
        "by_status": [
            {
                "status": r["status"],
                "count": r["count"],
                "total_amount": float(r["total_amount"]) if r["total_amount"] is not None else 0,
                "latest": r["latest"].isoformat() if r["latest"] else None,
            }
            for r in summary
        ],
        "diverged_count": diverged,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    sig = _sign_payload(payload)
    payload["hmac_signature"] = sig
    return JSONResponse(content=payload)


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    uvicorn.run("app:app", host="0.0.0.0", port=8080, log_level="info")

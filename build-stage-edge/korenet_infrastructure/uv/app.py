"""
Universal Visibility (UV) Service — KoreNet Production
Provides omni-visibility of transaction status across rails, ledger, and UV sources.
Fail-closed: refuses to start without DATABASE_CONNECTION_STRING.
Targets Azure SQL / SQL Server via pyodbc (PostgreSQL retired).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fail-gate: required configuration
# ---------------------------------------------------------------------------
DATABASE_CONNECTION_STRING = (
    os.environ.get("DATABASE_CONNECTION_STRING")
    or os.environ.get("FABRIC_DB_CONNECTION_STRING")
    or os.environ.get("KORENET_SQL_CONNECTION_STRING")
    or os.environ.get("SQL_CONNECTION_STRING")
    or os.environ.get("ConnectionStrings__SqlConnection")
    or os.environ.get("ConnectionStrings__FabricSqlDb")
    or os.environ.get("ConnectionStrings__KoreNetDb")
    or ""
)

if not DATABASE_CONNECTION_STRING and os.environ.get("SQL_SERVER", "").strip():
    # SQL_SERVER + SQL_DATABASE pair (Entra token auth handled by pyodbc layer
    # when no UID/PWD is present).
    _srv = os.environ["SQL_SERVER"].strip()
    if not _srv.lower().startswith("tcp:"):
        _srv = f"tcp:{_srv}"
    if "," not in _srv:
        _srv = f"{_srv},1433"
    _db = os.environ.get("SQL_DATABASE", "").strip() or "KoreNetProd"
    DATABASE_CONNECTION_STRING = f"Server={_srv};Database={_db};Encrypt=yes"

if not DATABASE_CONNECTION_STRING:
    raise RuntimeError(
        "[UV-FATAL] DATABASE_CONNECTION_STRING is required. "
        "Refusing to start without real database connectivity. "
        "Set DATABASE_CONNECTION_STRING, FABRIC_DB_CONNECTION_STRING or "
        "KORENET_SQL_CONNECTION_STRING env var."
    )

LICK_HMAC_KEY_RAW = os.environ.get("LICK__HmacKey") or os.environ.get(
    "UNIVERSAL_LICK_HMAC_KEY"
)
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


def _pyodbc_connstr(raw: str) -> str:
    """Convert an ADO-style or ODBC SQL connstring into a pyodbc connstr.

    Prefers the canonical parser in korenet_infrastructure when the package is
    importable; otherwise applies a minimal local ADO->ODBC conversion so the
    service still fails closed on malformed strings when deployed standalone.
    """
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            format_pyodbc_connstr,
        )

        return format_pyodbc_connstr(raw)
    except ImportError:
        pass
    raw = (raw or "").strip()
    if not raw:
        raise RuntimeError("[UV-FATAL] empty SQL connection string")
    if "DRIVER=" in raw.upper():
        return raw  # already an ODBC connstr
    params: Dict[str, str] = {}
    for pair in raw.split(";"):
        pair = pair.strip()
        if not pair or "=" not in pair:
            continue
        k, _, v = pair.partition("=")
        params[k.strip().lower()] = v.strip()
    server = params.get("server") or params.get("host") or params.get("data source")
    if not server:
        raise RuntimeError("[UV-FATAL] SQL connection string has no Server= component")
    if not server.lower().startswith("tcp:"):
        server = f"tcp:{server}"
    if "," not in server:
        server = f"{server},1433"
    database = params.get("database") or params.get("initial catalog") or "KoreNetProd"
    driver = os.environ.get("KORENET_SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server")
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
    ]
    uid = params.get("user id") or params.get("uid") or params.get("user")
    if uid:
        parts.append(f"UID={uid}")
        parts.append(f"PWD={params.get('password') or params.get('pwd') or ''}")
    auth = params.get("authentication")
    if auth:
        parts.append(f"Authentication={auth.replace(' ', '')}")
    parts.append("Encrypt=yes")
    parts.append("Connection Timeout=15")
    return ";".join(parts)


def _db_connect():
    """Open a pyodbc connection (fail-closed)."""
    import pyodbc

    return pyodbc.connect(_pyodbc_connstr(DATABASE_CONNECTION_STRING), autocommit=False)


class _AsyncSqlConn:
    """Async facade (legacy async-driver call surface) over a pyodbc connection."""

    def __init__(self, conn) -> None:
        self._conn = conn

    def _run(self, sql: str, params):
        cur = self._conn.cursor()
        cur.execute(sql, *params)
        return cur

    async def fetch(self, sql: str, *params):
        def _fetch():
            cur = self._run(sql, params)
            cols = [c[0] for c in cur.description] if cur.description else []
            return [dict(zip(cols, row)) for row in cur.fetchall()]

        return await asyncio.to_thread(_fetch)

    async def fetchrow(self, sql: str, *params):
        rows = await self.fetch(sql, *params)
        return rows[0] if rows else None

    async def fetchval(self, sql: str, *params):
        row = await self.fetchrow(sql, *params)
        if not row:
            return None
        return next(iter(row.values()))

    async def execute(self, sql: str, *params):
        def _exec():
            cur = self._run(sql, params)
            self._conn.commit()
            return cur.rowcount

        return await asyncio.to_thread(_exec)

    async def close(self):
        await asyncio.to_thread(self._conn.close)


class _SqlPool:
    """Async pool-compatible facade; opens a fresh pyodbc conn per acquire."""

    def acquire(self):
        pool = self

        class _Acquire:
            async def __aenter__(self) -> _AsyncSqlConn:
                self._conn = _AsyncSqlConn(await asyncio.to_thread(_db_connect))
                return self._conn

            async def __aexit__(self, *exc) -> None:
                try:
                    if exc[0] is not None:
                        await asyncio.to_thread(self._conn._conn.rollback)
                finally:
                    await self._conn.close()

        return _Acquire()

    async def close(self) -> None:
        return None


_db_pool: Optional[_SqlPool] = None


@app.on_event("startup")
async def startup() -> None:
    global _db_pool
    logger.info("[UV] Connecting to database...")
    _db_pool = _SqlPool()
    # Fail fast at startup: probe the connection once so a bad connstring is
    # surfaced immediately rather than on first request.
    probe = _db_pool.acquire()
    conn = await probe.__aenter__()
    await probe.__aexit__(None, None, None)
    logger.info("[UV] Database connectivity established.")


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
            SELECT TOP 1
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
            WHERE t.uetr = ?
            """,
            uetr,
        )

    if not row:
        raise HTTPException(
            status_code=404, detail=f"UETR {uetr!r} not found in UV visibility store"
        )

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
    status: Optional[str] = Query(
        None, description="Filter by status: PENDING, POSTED, SETTLED"
    ),
    corridor: Optional[str] = Query(None, description="Filter by corridor"),
) -> JSONResponse:
    """List transactions visible in the UV store."""
    if not _db_pool:
        raise HTTPException(status_code=503, detail="Database not ready")

    conditions = []
    params: List[Any] = []

    if status:
        conditions.append("status = ?")
        params.append(status.upper())
    if corridor:
        conditions.append("corridor = ?")
        params.append(corridor)

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    params.extend([offset, limit])

    async with _db_pool.acquire() as conn:
        rows = await conn.fetch(
            f"""
            SELECT uetr, status, rails_status, ledger_status, amount, currency,
                   corridor, created_at, settled_at
            FROM uv_transaction_visibility
            {where_clause}
            ORDER BY created_at DESC
            OFFSET (?) ROWS FETCH NEXT (?) ROWS ONLY
            """,
            *params,
        )

        total = await conn.fetchval(
            f"SELECT COUNT(*) FROM uv_transaction_visibility {where_clause}",
            *params[:-2] if params else [],
        )

    results = []
    for row in rows:
        results.append(
            {
                "uetr": row["uetr"],
                "status": row["status"],
                "rails_status": row["rails_status"],
                "ledger_status": row["ledger_status"],
                "amount": float(row["amount"]) if row["amount"] is not None else None,
                "currency": row["currency"],
                "corridor": row["corridor"],
                "created_at": (
                    row["created_at"].isoformat() if row["created_at"] else None
                ),
                "settled_at": (
                    row["settled_at"].isoformat() if row["settled_at"] else None
                ),
            }
        )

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
            WHERE rails_status <> ledger_status
              AND rails_status IS NOT NULL
              AND ledger_status IS NOT NULL
            """
        )

    payload = {
        "by_status": [
            {
                "status": r["status"],
                "count": r["count"],
                "total_amount": (
                    float(r["total_amount"]) if r["total_amount"] is not None else 0
                ),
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
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
    )
    uvicorn.run("app:app", host="0.0.0.0", port=8080, log_level="info")

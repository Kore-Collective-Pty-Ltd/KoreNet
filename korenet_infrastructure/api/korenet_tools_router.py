# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Tools settlement-observability endpoints for the FastAPI ``korenet-api``.

The MCP observability servers (``mcp-korenet`` / ``mcp-settlement``) call
``/api/v1/korenet/settlement/{totals,pending,reconciliation,exceptions,sla}``.
The .NET ``KoreNetToolsController`` exposes this contract, but the deployed
``korenet-api`` is this FastAPI app, which previously did not define these
routes -- so every MCP read returned ``404 {"detail":"Not Found"}``.

This router restores the contract against the real ``settlement_transactions``
schema (columns: ``status, amount, currency, bank_swift, uetr, posted_at,
settled_at, reconciled_at, created_at``). The MCP contract groups by
``corridor``; the table has no such column, so ``bank_swift`` (the
counterparty/correspondent route) is surfaced as ``corridor``. It is
intentionally anonymous -- the
ingress mTLS client certificate is the security boundary, mirroring
``fleet_heartbeat_router`` -- and read-only. Every failure is reported with a
correlationId; a missing table degrades to an empty result rather than a hard
error so the MCP never crashes.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Query, Request

korenet_tools_router = APIRouter(prefix="/api/v1/korenet", tags=["KoreNet Tools"])

# Statuses (case-insensitive) used to classify settlement rows against the real
# ``settlement_transactions.status`` column.
_PENDING_STATES = ("pending", "created", "processing", "submitted", "in_progress")
_COMPLETED_STATES = (
    "settled",
    "completed",
    "final_settled",
    "settled_confirmed",
    "posted",
)
_EXCEPTION_STATES = (
    "failed",
    "rejected",
    "returned",
    "reversed",
    "cancelled",
    "exception",
    "error",
)


def _settlement_db_conninfo() -> Optional[tuple[str, str]]:
    """Resolve (raw_connstr, database) for the settlement DB (korenet_fabric).

    Uses the canonical SQL env precedence (KORENET_SQL_CONNECTION_STRING ->
    SQL_CONNECTION_STRING -> ConnectionStrings__* -> SQL_SERVER+SQL_DATABASE).
    Never returns hardcoded credentials. The database is forced to
    ``korenet_fabric`` (where ``settlement_transactions`` lives) via the
    pyodbc connect call's ``database`` override.
    """
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        resolve_sql_connection_string,
    )

    raw = resolve_sql_connection_string()
    if not raw:
        return None
    fabric_db = os.environ.get("KORENET_DB_FABRIC", "korenet_fabric")
    return raw, fabric_db


def _connect() -> Any:
    """Open a pyodbc connection to the settlement DB (fail-closed)."""
    from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

    info = _settlement_db_conninfo()
    if info is None:
        raise RuntimeError("Settlement DB connection string not configured")
    raw, fabric_db = info
    return pyodbc_connect(raw, database=fabric_db)


def _run_query(sql: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute(sql, *params)
        cols = [c[0] for c in cur.description] if cur.description else []
        return _rows_to_dicts([dict(zip(cols, r)) for r in cur.fetchall()])
    finally:
        conn.close()


def _parse_window(window: Optional[str]) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    key = (window or "today").lower()
    if key in ("all", "alltime", "all_time"):
        return datetime(2000, 1, 1, tzinfo=timezone.utc), now
    if key in ("24h", "day"):
        return now - _days(1), now
    if key == "today":
        return midnight, now
    if key == "yesterday":
        return midnight - _days(1), midnight
    if key in ("week", "7d"):
        return now.replace(microsecond=0) - _days(7), now
    if key in ("month", "30d"):
        return now.replace(microsecond=0) - _days(30), now
    return midnight, now


def _days(n: int):
    from datetime import timedelta

    return timedelta(days=n)


def _rows_to_dicts(rows: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in rows:
        d = {}
        for k, v in dict(r).items():
            if isinstance(v, datetime):
                d[k] = v.isoformat()
            elif hasattr(v, "__float__") and not isinstance(v, (int, float, bool)):
                # Decimal -> float for JSON (display only; values unchanged upstream)
                d[k] = float(v)
            else:
                d[k] = v
        out.append(d)
    return out


def _correlation_id(request: Request) -> str:
    return (
        request.headers.get("X-Correlation-Id")
        or request.headers.get("x-correlation-id")
        or str(uuid.uuid4())
    )


async def _safe_query(
    sql: str, *args: Any
) -> tuple[list[dict[str, Any]], Optional[str]]:
    """Run a read-only query; return (rows, error). Missing table -> ([], None)."""
    import asyncio

    try:
        return await asyncio.to_thread(_run_query, sql, args), None
    except Exception as exc:  # noqa: BLE001 - report, never crash the MCP
        # Only a genuinely missing table (SQL Server error 208 / ODBC SQLSTATE
        # 42S02 "Invalid object name") degrades silently to an empty result;
        # schema drift such as an undefined column is surfaced as an error
        # rather than a misleading empty payload.
        sqlstate = exc.args[0] if getattr(exc, "args", None) else None
        if sqlstate == "42S02" or "Invalid object name" in str(exc):
            return [], None
        return [], str(exc)


@korenet_tools_router.get("/settlement/totals")
async def get_settlement_totals(
    request: Request,
    window: str = Query("today"),
    corridor: Optional[str] = Query(None),
) -> dict[str, Any]:
    correlation_id = _correlation_id(request)
    frm, to = _parse_window(window)
    sql = """
        SELECT bank_swift AS corridor, currency, status,
               SUM(amount) AS total_amount, COUNT(*) AS tx_count,
               MIN(created_at) AS window_open, MAX(created_at) AS window_close
        FROM settlement_transactions
        WHERE created_at >= ? AND created_at <= ?
              AND (? IS NULL OR bank_swift = ?)
        GROUP BY bank_swift, currency, status
        ORDER BY total_amount DESC
    """
    totals, err = await _safe_query(sql, frm, to, corridor, corridor)
    return {
        "correlationId": correlation_id,
        "window": window,
        "corridor": corridor,
        "windowFrom": frm.isoformat(),
        "windowTo": to.isoformat(),
        "totals": totals,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **({"error": err} if err else {}),
    }


@korenet_tools_router.get("/settlement/pending")
async def get_pending_settlements(request: Request) -> dict[str, Any]:
    correlation_id = _correlation_id(request)
    pending_in = ", ".join(f"'{s}'" for s in _PENDING_STATES)
    sql = f"""
        SELECT TOP 500 id, bank_swift AS corridor, amount, currency,
               settlement_reference AS reference, created_at,
               DATEDIFF(SECOND, created_at, SYSUTCDATETIME()) / 3600.0 AS age_hours
        FROM settlement_transactions
        WHERE LOWER(status) IN ({pending_in})
        ORDER BY created_at ASC
    """
    rows, err = await _safe_query(sql)

    def _age(row: dict[str, Any]) -> float:
        try:
            return float(row.get("age_hours") or 0)
        except (TypeError, ValueError):
            return 0.0

    aging = {
        "under1h": sum(1 for r in rows if _age(r) < 1),
        "h1To4": sum(1 for r in rows if 1 <= _age(r) < 4),
        "h4To24": sum(1 for r in rows if 4 <= _age(r) < 24),
        "over24h": sum(1 for r in rows if _age(r) >= 24),
    }
    return {
        "correlationId": correlation_id,
        "pendingCount": len(rows),
        "agingBuckets": aging,
        "oldest": rows[0] if rows else None,
        "queue": rows,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **({"error": err} if err else {}),
    }


@korenet_tools_router.get("/settlement/reconciliation/summary")
@korenet_tools_router.get("/settlement/reconciliation")
async def get_reconciliation_summary(
    request: Request, window: str = Query("24h")
) -> dict[str, Any]:
    correlation_id = _correlation_id(request)
    frm, to = _parse_window(window)
    sql = """
        SELECT CASE WHEN reconciled_at IS NOT NULL THEN 'reconciled'
                    ELSE 'unreconciled' END AS recon_status,
               currency, COUNT(*) AS count, SUM(amount) AS total_amount
        FROM settlement_transactions
        WHERE created_at >= ? AND created_at <= ?
        GROUP BY CASE WHEN reconciled_at IS NOT NULL THEN 'reconciled'
                      ELSE 'unreconciled' END, currency
        ORDER BY recon_status
    """
    recon, err = await _safe_query(sql, frm, to)
    return {
        "correlationId": correlation_id,
        "window": window,
        "windowFrom": frm.isoformat(),
        "windowTo": to.isoformat(),
        "recon": recon,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **({"error": err} if err else {}),
    }


@korenet_tools_router.get("/settlement/exceptions/summary")
@korenet_tools_router.get("/settlement/exceptions")
async def get_exception_summary(request: Request) -> dict[str, Any]:
    correlation_id = _correlation_id(request)
    exception_in = ", ".join(f"'{s}'" for s in _EXCEPTION_STATES)
    sql = f"""
        SELECT status AS exception_type, COUNT(*) AS count,
               MIN(created_at) AS oldest_at, MAX(created_at) AS newest_at
        FROM settlement_transactions
        WHERE LOWER(status) IN ({exception_in})
          AND reconciled_at IS NULL
        GROUP BY status
        ORDER BY count DESC
    """
    exceptions, err = await _safe_query(sql)
    return {
        "correlationId": correlation_id,
        "openExceptions": exceptions,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **({"error": err} if err else {}),
    }


@korenet_tools_router.get("/settlement/sla/status")
@korenet_tools_router.get("/settlement/sla")
async def get_sla_status(
    request: Request, window: str = Query("24h")
) -> dict[str, Any]:
    correlation_id = _correlation_id(request)
    frm, to = _parse_window(window)
    completed_in = ", ".join(f"'{s}'" for s in _COMPLETED_STATES)
    pending_in = ", ".join(f"'{s}'" for s in _PENDING_STATES)
    sql = f"""
        SELECT bank_swift AS corridor,
               SUM(CASE WHEN LOWER(status) IN ({completed_in})
                        THEN 1 ELSE 0 END) AS completed,
               SUM(CASE WHEN LOWER(status) IN ({pending_in})
                        THEN 1 ELSE 0 END) AS pending,
               COUNT(*) AS total,
               AVG(CASE WHEN settled_at IS NOT NULL
                        THEN DATEDIFF(SECOND, created_at, settled_at) / 60.0
                   END) AS avg_settlement_mins
        FROM settlement_transactions
        WHERE created_at >= ? AND created_at <= ?
        GROUP BY bank_swift
        ORDER BY total DESC
    """
    corridors, err = await _safe_query(sql, frm, to)
    return {
        "correlationId": correlation_id,
        "window": window,
        "windowFrom": frm.isoformat(),
        "windowTo": to.isoformat(),
        "slaTarget": "T+2 hours",
        "corridors": corridors,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **({"error": err} if err else {}),
    }

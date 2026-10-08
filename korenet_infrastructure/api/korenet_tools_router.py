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


def _settlement_db_dsn() -> Optional[dict[str, Any]]:
    """Resolve asyncpg connect kwargs for the settlement DB (korenet_fabric).

    Accepts either a libpq/asyncpg URI or an ADO-style ``Key=Value;`` string
    from the usual KoreNet environment variables. Never returns hardcoded
    credentials. The database is forced to ``korenet_fabric`` (where
    ``settlement_transactions`` lives) unless the connection string already
    specifies one.
    """
    raw = ""
    for key in (
        "KORENET_PG_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
        "ConnectionStrings__PostgresConnection",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "DATABASE_CONNECTION_STRING",
        "DATABASE_URL",
    ):
        val = os.environ.get(key, "").strip()
        if val:
            raw = val
            break
    if not raw:
        return None

    fabric_db = os.environ.get("KORENET_DB_FABRIC", "korenet_fabric")

    if raw.startswith("postgresql://") or raw.startswith("postgres://"):
        return {"dsn": raw}

    # ADO-style "Host=...;Database=...;Username=...;Password=...;" string.
    params: dict[str, str] = {}
    for pair in raw.split(";"):
        pair = pair.strip()
        if not pair or "=" not in pair:
            continue
        k, _, v = pair.partition("=")
        params[k.strip().lower()] = v.strip()

    host = params.get("host") or params.get("server")
    if not host:
        # Unknown format -- hand the raw string to asyncpg as a DSN and let it
        # decide; forcing kwargs would risk dropping credentials.
        return {"dsn": raw}

    kwargs: dict[str, Any] = {
        "host": host,
        "port": int(params.get("port", "5432")),
        "user": params.get("user id") or params.get("username") or params.get("user"),
        "password": params.get("password"),
        "database": params.get("database")
        or params.get("initial catalog")
        or fabric_db,
    }
    ssl_mode = (params.get("ssl mode") or params.get("sslmode") or "require").lower()
    if ssl_mode not in ("disable", "allow", "prefer"):
        kwargs["ssl"] = True
    return kwargs


async def _connect() -> Any:
    import asyncpg  # imported lazily so the router loads even if asyncpg is absent

    cfg = _settlement_db_dsn()
    if cfg is None:
        raise RuntimeError("Settlement DB connection string not configured")
    if "dsn" in cfg:
        return await asyncpg.connect(cfg["dsn"], timeout=10)
    return await asyncpg.connect(timeout=10, **cfg)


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
    conn = None
    try:
        conn = await _connect()
        rows = await conn.fetch(sql, *args)
        return _rows_to_dicts(rows), None
    except Exception as exc:  # noqa: BLE001 - report, never crash the MCP
        # Only a genuinely missing table (sqlstate 42P01) degrades silently to
        # an empty result; schema drift such as an undefined column (42703)
        # is surfaced as an error rather than a misleading empty payload.
        sqlstate = getattr(exc, "sqlstate", None)
        if sqlstate == "42P01" or "UndefinedTable" in type(exc).__name__:
            return [], None
        return [], str(exc)
    finally:
        if conn is not None:
            try:
                await conn.close()
            except Exception:  # noqa: BLE001
                pass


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
        WHERE created_at >= $1 AND created_at <= $2
              AND ($3::text IS NULL OR bank_swift = $3)
        GROUP BY bank_swift, currency, status
        ORDER BY total_amount DESC NULLS LAST
    """
    totals, err = await _safe_query(sql, frm, to, corridor)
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
    sql = """
        SELECT id, bank_swift AS corridor, amount, currency,
               settlement_reference AS reference, created_at,
               EXTRACT(EPOCH FROM (NOW() - created_at)) / 3600 AS age_hours
        FROM settlement_transactions
        WHERE lower(status) = ANY($1::text[])
        ORDER BY created_at ASC
        LIMIT 500
    """
    rows, err = await _safe_query(sql, list(_PENDING_STATES))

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
        WHERE created_at >= $1 AND created_at <= $2
        GROUP BY recon_status, currency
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
    sql = """
        SELECT status AS exception_type, COUNT(*) AS count,
               MIN(created_at) AS oldest_at, MAX(created_at) AS newest_at
        FROM settlement_transactions
        WHERE lower(status) = ANY($1::text[])
        GROUP BY status
        ORDER BY count DESC
    """
    exceptions, err = await _safe_query(sql, list(_EXCEPTION_STATES))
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
    sql = """
        SELECT bank_swift AS corridor,
               COUNT(*) FILTER (WHERE lower(status) = ANY($1::text[])) AS completed,
               COUNT(*) FILTER (WHERE lower(status) = ANY($2::text[])) AS pending,
               COUNT(*) AS total,
               AVG(EXTRACT(EPOCH FROM (settled_at - created_at)) / 60)
                   FILTER (WHERE settled_at IS NOT NULL) AS avg_settlement_mins
        FROM settlement_transactions
        WHERE created_at >= $3 AND created_at <= $4
        GROUP BY bank_swift
        ORDER BY total DESC
    """
    corridors, err = await _safe_query(
        sql, list(_COMPLETED_STATES), list(_PENDING_STATES), frm, to
    )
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

"""Postgres-backed NCD dashboard store (single shared DB for all NCD pods).

Consolidates the NCD portal's previously file-backed state — the instrument
registry (``/data/ncd_registry.json``), the global ISIN registry
(``/data/global_isin_registry.json``) and the sovereign audit log
(``/data/sovereign_audit_log.jsonl``) — into ONE Postgres database so every
NCD pod reads and writes the same source of truth instead of relying on a
per-pod PVC plus the StatefulSet leader/follower file-sync hack.

The target database is shared with the CRM dashboard. It is resolved from
``KORENET_DASHBOARD_DB`` (default ``korenet_crm``) so both dashboards point at a
single Postgres DB, configurable without code changes.

All persistence is fail-closed: when ``KORENET_PG_CONNECTION_STRING`` is set the
store is authoritative and errors are raised, never silently swallowed
(AGENTS.md: "Do not silently suppress errors"). When the connection string is
absent the caller falls back to the legacy file store.
"""

from __future__ import annotations

import json
import os
from typing import Any

from korenet_infrastructure.persistence.sync_ledger_schema import psycopg2_connect
from korenet_infrastructure.persistence import ncd_event_outbox

# Single shared dashboard database (NCD + CRM). Override via env; defaults to the
# database CRM already runs on so the two dashboards converge on one DB.
DEFAULT_DASHBOARD_DB = "korenet_crm"

NCD_STORE_MIGRATION_ID = "20260623_ncd_dashboard_pg_store"

NCD_STORE_DDL = """
CREATE TABLE IF NOT EXISTS ncd_instrument_registry (
    ncd_id          TEXT PRIMARY KEY,
    instrument      JSONB NOT NULL,
    isin            TEXT,
    cusip           TEXT,
    cins            TEXT,
    uetr            TEXT,
    status          TEXT,
    sovereign_certified BOOLEAN NOT NULL DEFAULT FALSE,
    position        INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ncd_registry_isin   ON ncd_instrument_registry (isin);
CREATE INDEX IF NOT EXISTS idx_ncd_registry_cusip  ON ncd_instrument_registry (cusip);
CREATE INDEX IF NOT EXISTS idx_ncd_registry_uetr   ON ncd_instrument_registry (uetr);
CREATE INDEX IF NOT EXISTS idx_ncd_registry_status ON ncd_instrument_registry (status);
CREATE INDEX IF NOT EXISTS idx_ncd_registry_pos    ON ncd_instrument_registry (position);

CREATE TABLE IF NOT EXISTS ncd_instrument_revisions (
    revision_id    TEXT PRIMARY KEY,
    ncd_id         TEXT NOT NULL,
    instrument     JSONB NOT NULL,
    operation      TEXT NOT NULL,
    actor          TEXT NOT NULL,
    recorded_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ncd_revisions_recorded
    ON ncd_instrument_revisions (ncd_id, recorded_at DESC);

CREATE TABLE IF NOT EXISTS ncd_global_isin_registry (
    registry_key    TEXT PRIMARY KEY,
    payload         JSONB NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ncd_audit_log (
    id              BIGSERIAL PRIMARY KEY,
    recorded_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    event           JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ncd_audit_recorded ON ncd_audit_log (recorded_at DESC);

CREATE TABLE IF NOT EXISTS persistence_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
);
"""

# The single payload key under which the global ISIN registry dict is stored.
_GLOBAL_KEY = "global_isin_registry"


def dashboard_database_name() -> str:
    """Single shared Postgres DB for all dashboard pods (NCD + CRM)."""
    return os.environ.get("KORENET_DASHBOARD_DB", "").strip() or DEFAULT_DASHBOARD_DB


def _raw_conn_string() -> str:
    return os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()


def pg_enabled() -> bool:
    """True when a Postgres connection string is configured (store is authoritative)."""
    return bool(_raw_conn_string())


def _connect():
    return psycopg2_connect(_raw_conn_string(), database=dashboard_database_name())


_SCHEMA_READY = False


def ensure_schema(cur) -> None:
    """Run the NCD store DDL at most once per process (idempotent)."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    cur.execute(NCD_STORE_DDL)
    cur.execute(
        """INSERT INTO persistence_schema_migrations (migration_id, description)
           VALUES (%s, %s) ON CONFLICT (migration_id) DO NOTHING""",
        (
            NCD_STORE_MIGRATION_ID,
            "NCD dashboard Postgres store (registry/global/audit)",
        ),
    )
    _SCHEMA_READY = True


def _extract(inst: dict) -> tuple:
    """Pull searchable columns out of an instrument dict for indexed lookup."""

    def s(key: str) -> str | None:
        v = inst.get(key)
        return str(v) if v not in (None, "") else None

    return (
        s("isin"),
        s("cusip"),
        s("cins"),
        s("uetr"),
        (s("status") or "ACTIVE"),
        bool(inst.get("sovereign_certified")),
    )


# ---------------------------------------------------------------------------
# Instrument registry (full source of truth — replaces ncd_registry.json)
# ---------------------------------------------------------------------------
def load_registry() -> list[dict]:
    """Return all instruments ordered by their stored position (insertion order)."""
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                "SELECT instrument FROM ncd_instrument_registry ORDER BY position ASC, created_at ASC"
            )
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def save_registry(instruments: list[dict]) -> None:
    """Replace the full registry with ``instruments`` (upsert + prune removed).

    Mirrors the file store's whole-list write semantics: instruments present in
    the list are upserted (preserving order via ``position``), and any ncd_id no
    longer in the list is deleted, all within one transaction.
    """
    if ncd_event_outbox.enabled():
        raise RuntimeError("Bulk registry replacement is unsupported with the NCD outbox enabled")
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            keep_ids: list[str] = []
            for pos, inst in enumerate(instruments):
                if not isinstance(inst, dict) or not inst.get("ncd_id"):
                    continue
                ncd_id = str(inst["ncd_id"])
                keep_ids.append(ncd_id)
                isin, cusip, cins, uetr, status, certified = _extract(inst)
                cur.execute(
                    """INSERT INTO ncd_instrument_registry
                           (ncd_id, instrument, isin, cusip, cins, uetr, status,
                            sovereign_certified, position, updated_at)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                       ON CONFLICT (ncd_id) DO UPDATE SET
                           instrument          = EXCLUDED.instrument,
                           isin                = EXCLUDED.isin,
                           cusip               = EXCLUDED.cusip,
                           cins                = EXCLUDED.cins,
                           uetr                = EXCLUDED.uetr,
                           status              = EXCLUDED.status,
                           sovereign_certified = EXCLUDED.sovereign_certified,
                           position            = EXCLUDED.position,
                           updated_at          = NOW()""",
                    (
                        ncd_id,
                        json.dumps(inst, default=str),
                        isin,
                        cusip,
                        cins,
                        uetr,
                        status,
                        certified,
                        pos,
                    ),
                )
            if keep_ids:
                cur.execute(
                    "DELETE FROM ncd_instrument_registry WHERE NOT (ncd_id = ANY(%s))",
                    (keep_ids,),
                )
            else:
                cur.execute("DELETE FROM ncd_instrument_registry")
    finally:
        conn.close()


def update_instrument(
    instrument: dict,
    *,
    expected_instrument: dict,
    expected_ncd_id: str,
    expected_kore_id: str,
    expected_isin: str,
    revision_id: str = "",
    operation: str = "UPDATE_INSTRUMENT",
    actor: str = "system",
) -> int:
    """Update exactly one locked instrument row without rewriting the registry."""
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """SELECT instrument
                     FROM ncd_instrument_registry
                    WHERE ncd_id = %s
                      AND COALESCE(instrument->>'instrument_kore_id', '') = %s
                      AND COALESCE(isin, '') = %s
                    FOR UPDATE""",
                (expected_ncd_id, expected_kore_id, expected_isin),
            )
            rows = cur.fetchall()
            if len(rows) != 1:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: expected exactly one "
                    f"locked row, found {len(rows)}"
                )
            if rows[0][0] != expected_instrument:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: selected instrument "
                    "changed concurrently"
                )
            if revision_id:
                cur.execute(
                    """INSERT INTO ncd_instrument_revisions
                           (revision_id, ncd_id, instrument, operation, actor)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        revision_id,
                        expected_ncd_id,
                        json.dumps(expected_instrument, default=str),
                        operation,
                        actor,
                    ),
                )
            isin, cusip, cins, uetr, status, certified = _extract(instrument)
            cur.execute(
                """UPDATE ncd_instrument_registry
                      SET instrument = %s,
                          isin = %s,
                          cusip = %s,
                          cins = %s,
                          uetr = %s,
                          status = %s,
                          sovereign_certified = %s,
                          updated_at = NOW()
                    WHERE ncd_id = %s
                      AND COALESCE(instrument->>'instrument_kore_id', '') = %s
                      AND COALESCE(isin, '') = %s""",
                (
                    json.dumps(instrument, default=str),
                    isin,
                    cusip,
                    cins,
                    uetr,
                    status,
                    certified,
                    expected_ncd_id,
                    expected_kore_id,
                    expected_isin,
                ),
            )
            if cur.rowcount != 1:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: update affected "
                    f"{cur.rowcount} rows"
                )
            ncd_event_outbox.stage_change(cur, "UPDATE", instrument)
            return 1
    finally:
        conn.close()


def list_instrument_revisions(ncd_id: str, *, limit: int = 100) -> list[dict]:
    """List immutable prior snapshots for one instrument, newest first."""
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """SELECT revision_id, operation, actor, recorded_at, instrument
                     FROM ncd_instrument_revisions
                    WHERE ncd_id = %s
                    ORDER BY recorded_at DESC
                    LIMIT %s""",
                (ncd_id, max(1, min(int(limit), 500))),
            )
            return [
                {
                    "revision_id": row[0],
                    "operation": row[1],
                    "actor": row[2],
                    "recorded_at": row[3].isoformat(),
                    "instrument": row[4],
                }
                for row in cur.fetchall()
            ]
    finally:
        conn.close()


def get_instrument_revision(ncd_id: str, revision_id: str) -> dict | None:
    """Load one immutable snapshot scoped to its NCD ID."""
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """SELECT revision_id, operation, actor, recorded_at, instrument
                     FROM ncd_instrument_revisions
                    WHERE ncd_id = %s AND revision_id = %s""",
                (ncd_id, revision_id),
            )
            row = cur.fetchone()
            if row is None:
                return None
            return {
                "revision_id": row[0],
                "operation": row[1],
                "actor": row[2],
                "recorded_at": row[3].isoformat(),
                "instrument": row[4],
            }
    finally:
        conn.close()


def insert_instrument(instrument: dict, *, position: int) -> int:
    """Insert one new instrument and reject every identifier collision."""
    ncd_id = str(instrument.get("ncd_id") or "")
    kore_id = str(instrument.get("instrument_kore_id") or "")
    if not ncd_id or not kore_id:
        raise RuntimeError("NCD ID and KoreID are required for single-row insert")
    isin, cusip, cins, uetr, status, certified = _extract(instrument)
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """SELECT COUNT(*)
                     FROM ncd_instrument_registry
                    WHERE ncd_id = %s
                       OR COALESCE(instrument->>'instrument_kore_id', '') = %s
                       OR (%s IS NOT NULL AND isin = %s)
                       OR (%s IS NOT NULL AND cusip = %s)
                       OR (%s IS NOT NULL AND cins = %s)""",
                (ncd_id, kore_id, isin, isin, cusip, cusip, cins, cins),
            )
            if int(cur.fetchone()[0]) != 0:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: identifier collision"
                )
            cur.execute(
                """INSERT INTO ncd_instrument_registry
                       (ncd_id, instrument, isin, cusip, cins, uetr, status,
                        sovereign_certified, position, updated_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())""",
                (
                    ncd_id,
                    json.dumps(instrument, default=str),
                    isin,
                    cusip,
                    cins,
                    uetr,
                    status,
                    certified,
                    int(position),
                ),
            )
            if cur.rowcount != 1:
                raise RuntimeError(
                    f"Protected Asset Boundary Violation: insert affected {cur.rowcount} rows"
                )
            ncd_event_outbox.stage_change(cur, "INSERT", instrument)
            return 1
    finally:
        conn.close()


def delete_instrument(
    *,
    expected_instrument: dict,
    expected_ncd_id: str,
    expected_kore_id: str,
    expected_isin: str,
) -> int:
    """Delete exactly one unchanged instrument row."""
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """DELETE FROM ncd_instrument_registry
                    WHERE ncd_id = %s
                      AND COALESCE(instrument->>'instrument_kore_id', '') = %s
                      AND COALESCE(isin, '') = %s
                      AND instrument = %s::jsonb""",
                (
                    expected_ncd_id,
                    expected_kore_id,
                    expected_isin,
                    json.dumps(expected_instrument, default=str),
                ),
            )
            if cur.rowcount != 1:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: delete affected "
                    f"{cur.rowcount} rows"
                )
            ncd_event_outbox.stage_change(cur, "DELETE", expected_instrument)
            return 1
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Global ISIN registry (single dict — replaces global_isin_registry.json)
# ---------------------------------------------------------------------------
def load_global_isin_registry() -> dict[str, Any] | None:
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                "SELECT payload FROM ncd_global_isin_registry WHERE registry_key = %s",
                (_GLOBAL_KEY,),
            )
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def save_global_isin_registry(payload: dict[str, Any]) -> None:
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """INSERT INTO ncd_global_isin_registry (registry_key, payload, updated_at)
                   VALUES (%s, %s, NOW())
                   ON CONFLICT (registry_key) DO UPDATE SET
                       payload = EXCLUDED.payload, updated_at = NOW()""",
                (_GLOBAL_KEY, json.dumps(payload, default=str)),
            )
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Audit log (append-only — replaces sovereign_audit_log.jsonl)
# ---------------------------------------------------------------------------
def append_audit(record: dict) -> None:
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                "INSERT INTO ncd_audit_log (event) VALUES (%s)",
                (json.dumps(record, default=str),),
            )
    finally:
        conn.close()


def iter_audit(limit: int = 1000) -> list[dict]:
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                "SELECT event FROM ncd_audit_log ORDER BY recorded_at DESC LIMIT %s",
                (int(limit),),
            )
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def _sql_dispatch(function):
    from functools import wraps

    @wraps(function)
    def dispatch(*args, **kwargs):
        if os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip():
            from ncd_sql_store import from_env
            return getattr(from_env(), function.__name__)(*args, **kwargs)
        if os.environ.get("NCD_PERSISTENCE_TEST_MODE") != "true":
            raise RuntimeError("NCD requires MSSQL persistence; legacy stores are test-only")
        return function(*args, **kwargs)
    return dispatch


load_registry = _sql_dispatch(load_registry)
save_registry = _sql_dispatch(save_registry)
update_instrument = _sql_dispatch(update_instrument)
insert_instrument = _sql_dispatch(insert_instrument)
delete_instrument = _sql_dispatch(delete_instrument)
list_instrument_revisions = _sql_dispatch(list_instrument_revisions)
get_instrument_revision = _sql_dispatch(get_instrument_revision)
load_global_isin_registry = _sql_dispatch(load_global_isin_registry)
save_global_isin_registry = _sql_dispatch(save_global_isin_registry)
append_audit = _sql_dispatch(append_audit)
iter_audit = _sql_dispatch(iter_audit)

"""Azure SQL-backed NCD dashboard store (single shared DB for all NCD pods).

Consolidates the NCD portal's previously file-backed state — the instrument
registry (``/data/ncd_registry.json``), the global ISIN registry
(``/data/global_isin_registry.json``) and the sovereign audit log
(``/data/sovereign_audit_log.jsonl``) — into ONE Azure SQL database so every
NCD pod reads and writes the same source of truth instead of relying on a
per-pod PVC plus the StatefulSet leader/follower file-sync hack.

The target database is shared with the CRM dashboard. It is resolved from
``KORENET_DASHBOARD_DB`` (default ``korenet_crm``) so both dashboards point at a
single Azure SQL database, configurable without code changes.

All persistence is fail-closed: when a KoreNet SQL connection string is set the
store is authoritative and errors are raised, never silently swallowed
(AGENTS.md: "Do not silently suppress errors"). When the connection string is
absent the caller falls back to the legacy file store.
"""

from __future__ import annotations

import json
import os
from typing import Any

from korenet_infrastructure.persistence import ncd_event_outbox
from korenet_infrastructure.persistence.sync_ledger_schema import psycopg2_connect

# Single shared dashboard database (NCD + CRM). Override via env; defaults to the
# database CRM already runs on so the two dashboards converge on one DB.
DEFAULT_DASHBOARD_DB = "korenet_crm"

NCD_STORE_MIGRATION_ID = "20260623_ncd_dashboard_sql_store"

NCD_STORE_DDL = """
IF OBJECT_ID(N'ncd_instrument_registry', N'U') IS NULL
CREATE TABLE ncd_instrument_registry (
    ncd_id          NVARCHAR(450) PRIMARY KEY,
    instrument      NVARCHAR(MAX) NOT NULL CHECK (ISJSON(instrument) = 1),
    isin            NVARCHAR(128),
    cusip           NVARCHAR(128),
    cins            NVARCHAR(128),
    uetr            NVARCHAR(128),
    status          NVARCHAR(64),
    sovereign_certified BIT NOT NULL DEFAULT 0,
    position        INT NOT NULL DEFAULT 0,
    created_at      DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at      DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_registry_isin' AND object_id = OBJECT_ID(N'ncd_instrument_registry'))
    CREATE INDEX idx_ncd_registry_isin ON ncd_instrument_registry (isin);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_registry_cusip' AND object_id = OBJECT_ID(N'ncd_instrument_registry'))
    CREATE INDEX idx_ncd_registry_cusip ON ncd_instrument_registry (cusip);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_registry_uetr' AND object_id = OBJECT_ID(N'ncd_instrument_registry'))
    CREATE INDEX idx_ncd_registry_uetr ON ncd_instrument_registry (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_registry_status' AND object_id = OBJECT_ID(N'ncd_instrument_registry'))
    CREATE INDEX idx_ncd_registry_status ON ncd_instrument_registry (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_registry_pos' AND object_id = OBJECT_ID(N'ncd_instrument_registry'))
    CREATE INDEX idx_ncd_registry_pos ON ncd_instrument_registry (position);

IF OBJECT_ID(N'ncd_instrument_revisions', N'U') IS NULL
CREATE TABLE ncd_instrument_revisions (
    revision_id    NVARCHAR(450) PRIMARY KEY,
    ncd_id         NVARCHAR(450) NOT NULL,
    instrument     NVARCHAR(MAX) NOT NULL CHECK (ISJSON(instrument) = 1),
    operation      NVARCHAR(128) NOT NULL,
    actor          NVARCHAR(256) NOT NULL,
    recorded_at    DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_revisions_recorded' AND object_id = OBJECT_ID(N'ncd_instrument_revisions'))
    CREATE INDEX idx_ncd_revisions_recorded ON ncd_instrument_revisions (ncd_id, recorded_at DESC);

IF OBJECT_ID(N'ncd_global_isin_registry', N'U') IS NULL
CREATE TABLE ncd_global_isin_registry (
    registry_key    NVARCHAR(450) PRIMARY KEY,
    payload         NVARCHAR(MAX) NOT NULL CHECK (ISJSON(payload) = 1),
    updated_at      DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'ncd_audit_log', N'U') IS NULL
CREATE TABLE ncd_audit_log (
    id              BIGINT IDENTITY(1,1) PRIMARY KEY,
    recorded_at     DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    event           NVARCHAR(MAX) NOT NULL CHECK (ISJSON(event) = 1)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ncd_audit_recorded' AND object_id = OBJECT_ID(N'ncd_audit_log'))
    CREATE INDEX idx_ncd_audit_recorded ON ncd_audit_log (recorded_at DESC);

IF OBJECT_ID(N'persistence_schema_migrations', N'U') IS NULL
CREATE TABLE persistence_schema_migrations (
    migration_id NVARCHAR(450) PRIMARY KEY,
    applied_at DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    description NVARCHAR(MAX)
);
"""

# The single payload key under which the global ISIN registry dict is stored.
_GLOBAL_KEY = "global_isin_registry"


def _decode_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def dashboard_database_name() -> str:
    """Single shared Azure SQL database for all dashboard pods (NCD + CRM)."""
    return (
        os.environ.get("KORENET_SQL_DATABASE", "").strip()
        or os.environ.get("KORENET_DASHBOARD_DB", "").strip()
        or DEFAULT_DASHBOARD_DB
    )


def _raw_conn_string() -> str:
    for name in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
    ):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def sql_enabled() -> bool:
    """True when the authoritative Azure SQL store is configured."""
    return bool(_raw_conn_string())


pg_enabled = sql_enabled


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
        """IF NOT EXISTS (
               SELECT 1 FROM persistence_schema_migrations WITH (UPDLOCK, HOLDLOCK)
               WHERE migration_id = ?
           )
           INSERT INTO persistence_schema_migrations (migration_id, description)
           VALUES (?, ?)""",
        (
            NCD_STORE_MIGRATION_ID,
            NCD_STORE_MIGRATION_ID,
            "NCD dashboard Azure SQL store (registry/global/audit)",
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
            return [_decode_json(row[0]) for row in cur.fetchall()]
    finally:
        conn.close()


def save_registry(instruments: list[dict]) -> None:
    """Replace the full registry with ``instruments`` (upsert + prune removed).

    Mirrors the file store's whole-list write semantics: instruments present in
    the list are upserted (preserving order via ``position``), and any ncd_id no
    longer in the list is deleted, all within one transaction.
    """
    if ncd_event_outbox.enabled():
        raise RuntimeError(
            "Bulk registry replacement is unsupported with the NCD outbox enabled"
        )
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
                    """MERGE ncd_instrument_registry WITH (HOLDLOCK) AS target
                       USING (SELECT ? AS ncd_id) AS source
                          ON target.ncd_id = source.ncd_id
                       WHEN MATCHED THEN UPDATE SET
                           instrument = ?, isin = ?, cusip = ?, cins = ?, uetr = ?,
                           status = ?, sovereign_certified = ?, position = ?,
                           updated_at = SYSUTCDATETIME()
                       WHEN NOT MATCHED THEN
                           INSERT (ncd_id, instrument, isin, cusip, cins, uetr, status,
                                   sovereign_certified, position, updated_at)
                           VALUES (source.ncd_id, ?, ?, ?, ?, ?, ?, ?, ?,
                                   SYSUTCDATETIME());""",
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
                placeholders = ", ".join("?" for _ in keep_ids)
                cur.execute(
                    f"DELETE FROM ncd_instrument_registry WHERE ncd_id NOT IN ({placeholders})",
                    tuple(keep_ids),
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
                     FROM ncd_instrument_registry WITH (UPDLOCK, ROWLOCK, HOLDLOCK)
                    WHERE ncd_id = ?
                      AND COALESCE(JSON_VALUE(instrument, '$.instrument_kore_id'), '') = ?
                      AND COALESCE(isin, '') = ?""",
                (expected_ncd_id, expected_kore_id, expected_isin),
            )
            rows = cur.fetchall()
            if len(rows) != 1:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: expected exactly one "
                    f"locked row, found {len(rows)}"
                )
            if _decode_json(rows[0][0]) != expected_instrument:
                raise RuntimeError(
                    "Protected Asset Boundary Violation: selected instrument "
                    "changed concurrently"
                )
            if revision_id:
                cur.execute(
                    """INSERT INTO ncd_instrument_revisions
                           (revision_id, ncd_id, instrument, operation, actor)
                       VALUES (?, ?, ?, ?, ?)""",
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
                      SET instrument = ?,
                          isin = ?,
                          cusip = ?,
                          cins = ?,
                          uetr = ?,
                          status = ?,
                          sovereign_certified = ?,
                          updated_at = SYSUTCDATETIME()
                    WHERE ncd_id = ?
                      AND COALESCE(JSON_VALUE(instrument, '$.instrument_kore_id'), '') = ?
                      AND COALESCE(isin, '') = ?""",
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
                """SELECT TOP (?) revision_id, operation, actor, recorded_at, instrument
                     FROM ncd_instrument_revisions
                    WHERE ncd_id = ?
                    ORDER BY recorded_at DESC""",
                (max(1, min(int(limit), 500)), ncd_id),
            )
            return [
                {
                    "revision_id": row[0],
                    "operation": row[1],
                    "actor": row[2],
                    "recorded_at": row[3].isoformat(),
                    "instrument": _decode_json(row[4]),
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
                    WHERE ncd_id = ? AND revision_id = ?""",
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
                "instrument": _decode_json(row[4]),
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
                    WHERE ncd_id = ?
                       OR COALESCE(JSON_VALUE(instrument, '$.instrument_kore_id'), '') = ?
                       OR (? IS NOT NULL AND isin = ?)
                       OR (? IS NOT NULL AND cusip = ?)
                       OR (? IS NOT NULL AND cins = ?)""",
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
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME())""",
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
                    WHERE ncd_id = ?
                      AND COALESCE(JSON_VALUE(instrument, '$.instrument_kore_id'), '') = ?
                      AND COALESCE(isin, '') = ?
                      AND instrument = ?""",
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
                "SELECT payload FROM ncd_global_isin_registry WHERE registry_key = ?",
                (_GLOBAL_KEY,),
            )
            row = cur.fetchone()
            return _decode_json(row[0]) if row else None
    finally:
        conn.close()


def save_global_isin_registry(payload: dict[str, Any]) -> None:
    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            ensure_schema(cur)
            cur.execute(
                """MERGE ncd_global_isin_registry WITH (HOLDLOCK) AS target
                   USING (SELECT ? AS registry_key, ? AS payload) AS source
                      ON target.registry_key = source.registry_key
                   WHEN MATCHED THEN
                       UPDATE SET payload = source.payload, updated_at = SYSUTCDATETIME()
                   WHEN NOT MATCHED THEN
                       INSERT (registry_key, payload, updated_at)
                       VALUES (source.registry_key, source.payload, SYSUTCDATETIME());""",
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
                "INSERT INTO ncd_audit_log (event) VALUES (?)",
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
                "SELECT TOP (?) event FROM ncd_audit_log ORDER BY recorded_at DESC",
                (int(limit),),
            )
            return [_decode_json(row[0]) for row in cur.fetchall()]
    finally:
        conn.close()

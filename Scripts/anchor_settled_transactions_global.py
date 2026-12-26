#!/usr/bin/env python3
"""

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402
Anchor all globally settled transactions in the Citidirect UETR registry.

Reads settled rows from PostgreSQL `transactions` (and `transaction_legs` when
present), registers each canonical UETR in citidirect_uetr_registry + Redis
mirror, and emits structured JSON logs with uetr, koreId, and transactionId.

correlationId: GLOBAL-UETR-ANCHOR
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

CORRELATION_ID = os.environ.get("CORRELATION_ID", "GLOBAL-UETR-ANCHOR")

SETTLED_STATUS = frozenset(
    {"SETTLED", "COMPLETED", "FINALIZED", "POSTED", "SYNCED", "ANCHORED", "VERIFIED"}
)


def _log(event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            },
            default=str,
        ),
        flush=True,
    )


_PG_SECRET_KEYS = (
    "KORENET_SQL_CONNECTION_STRING",
    "KORENET_SQL_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
    "KORENET_SQL_CONNECTION_STRING_CRM",
    "ConnectionStrings__DefaultConnection",
    "LEDGER_DB_CONNECTION_STRING",
)


def _resolve_pg_connection() -> str:
    for key in _PG_SECRET_KEYS:
        raw = os.environ.get(key, "").strip()
        if raw:
            return _normalize_pg(raw)

    try:
        import base64
        import subprocess

        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in _PG_SECRET_KEYS:
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                decoded = base64.b64decode(out).decode("utf-8").strip()
                if decoded:
                    return _normalize_pg(decoded)
    except Exception:
        pass
    return ""


def _normalize_pg(raw: str) -> str:
    """Accept an ADO/ODBC SQL connstring and pin it for downstream consumers."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    os.environ["KORENET_SQL_CONNECTION_STRING"] = raw
    return raw


_SCAFFOLD_SCHEMA_SQL = """
IF OBJECT_ID('scaffold_service_records', 'U') IS NULL
CREATE TABLE scaffold_service_records (
    service_name NVARCHAR(256) NOT NULL,
    item_id NVARCHAR(256) NOT NULL,
    payload NVARCHAR(MAX) NOT NULL,
    tenant_id NVARCHAR(256) NOT NULL DEFAULT '',
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_scaffold_service_records PRIMARY KEY (service_name, item_id)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_scaffold_service_name')
CREATE INDEX idx_scaffold_service_name ON scaffold_service_records(service_name);
IF OBJECT_ID('scaffold_service_audit', 'U') IS NULL
CREATE TABLE scaffold_service_audit (
    audit_id NVARCHAR(128) NOT NULL PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    item_id NVARCHAR(256) NOT NULL,
    action NVARCHAR(64) NOT NULL,
    payload NVARCHAR(MAX),
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_scaffold_audit_service')
CREATE INDEX idx_scaffold_audit_service ON scaffold_service_audit(service_name);
"""


def _ensure_scaffold_schema() -> None:
    db_crm = os.environ.get("KORENET_DB_CRM", "korenet_crm")
    conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not conn_str:
        return
    conn = _sql_connect(conn_str, database=db_crm)
    try:
        cur = conn.cursor()
        for stmt in _SCAFFOLD_SCHEMA_SQL.split(";"):
            if stmt.strip():
                cur.execute(stmt)
        if not any(
            "tenant_id" in str(getattr(c, "column_name", c[0])).lower()
            for c in cur.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name='scaffold_service_records'"
            )
        ):
            cur.execute(
                "ALTER TABLE scaffold_service_records "
                "ADD tenant_id NVARCHAR(256) NOT NULL DEFAULT ''"
            )
        conn.commit()
    finally:
        conn.close()


def _bootstrap_runtime_secrets() -> None:
    """Load Redis (and other) runtime secrets from k8s when running outside the pod."""
    if os.environ.get("REDIS_CONNECTION_STRING", "").strip():
        return
    try:
        import base64
        import subprocess

        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in (
            "REDIS_CONNECTION_STRING",
            "redis-connection-string",
            "KORENET_REDIS_URL",
        ):
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                decoded = base64.b64decode(out).decode("utf-8").strip()
                if decoded:
                    os.environ["REDIS_CONNECTION_STRING"] = decoded
                    return
    except Exception:
        pass


def _fetch_settled_transactions(conn) -> List[Dict[str, Any]]:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        sync_ledger_database_name,
    )

    db_name = sync_ledger_database_name()
    cur = conn.cursor()
    rows: List[Dict[str, Any]] = []

    try:
        cur.execute(
            """
            SELECT kore_id, uetr, status, core_status, kore_status, amount, currency,
                   COALESCE(
                       NULLIF(data->>'transactionId', ''),
                       NULLIF(data->>'payment_id', ''),
                       NULLIF(data->>'paymentId', ''),
                       kore_id
                   ) AS transaction_id
            FROM transactions
            WHERE uetr IS NOT NULL AND TRIM(uetr) <> ''
              AND (
                    UPPER(COALESCE(status, '')) IN ('SETTLED','COMPLETED','FINALIZED')
                 OR UPPER(COALESCE(core_status, '')) IN ('POSTED','SETTLED')
                 OR UPPER(COALESCE(kore_status, '')) IN ('SYNCED','ANCHORED','VERIFIED')
              )
            ORDER BY updated_at DESC NULLS LAST
            """
        )
        cols = [d[0] for d in cur.description]
        rows.extend(dict(zip(cols, row)) for row in cur.fetchall())
    except Exception as exc:
        _log("transactions_query_skipped", database=db_name, error=str(exc))

    try:
        cur.execute(
            """
            SELECT tl.transaction_id,
                   tl.settlement_status,
                   t.kore_id,
                   t.uetr,
                   t.status,
                   t.core_status,
                   t.kore_status
            FROM transaction_legs tl
            LEFT JOIN transactions t
              ON t.kore_id = TRY_CONVERT(NVARCHAR(MAX), tl.transaction_id)
              OR t.kore_id = tl.transaction_id
            WHERE UPPER(COALESCE(tl.settlement_status, '')) IN ('SETTLED','FINALIZED')
              AND t.uetr IS NOT NULL AND TRIM(t.uetr) <> ''
            """
        )
        cols = [d[0] for d in cur.description]
        for row in cur.fetchall():
            item = dict(zip(cols, row))
            txn_id = str(item.get("transaction_id") or item.get("kore_id") or "")
            if not txn_id:
                continue
            rows.append(
                {
                    "kore_id": item.get("kore_id") or txn_id,
                    "uetr": item.get("uetr"),
                    "status": item.get("status") or item.get("settlement_status"),
                    "core_status": item.get("core_status"),
                    "kore_status": item.get("kore_status"),
                    "transaction_id": txn_id,
                    "source": "transaction_legs",
                }
            )
    except Exception as exc:
        _log("transaction_legs_query_skipped", error=str(exc))

    return _dedupe_rows(rows)


def _dedupe_rows(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: set[Tuple[str, str]] = set()
    out: List[Dict[str, Any]] = []
    for row in rows:
        kore_id = str(row.get("kore_id") or "").strip()
        uetr = str(row.get("uetr") or "").strip()
        if not kore_id or not uetr:
            continue
        key = (kore_id, uetr.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


STATE_BACKFILL_ANCHORED = "BACKFILL_ANCHORED"


def _anchor_row(row: Dict[str, Any], *, dry_run: bool) -> Dict[str, Any]:
    from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
        STATE_CREDENTIALS_PENDING,
        get_anchor,
        register_dispatch_anchor,
    )
    from korenet_infrastructure.uetr import canonical_uetr

    kore_id = str(row.get("kore_id") or "").strip()
    txn_id = str(row.get("transaction_id") or kore_id).strip()
    uetr_raw = str(row.get("uetr") or "").strip()
    canonical = canonical_uetr(uetr_raw)
    # W11 de-fabrication: this script performs NO dispatch — it only backfills
    # registry anchors for rows already marked settled in the DB. Registry
    # state must not claim a dispatch this script did not perform.
    truth_note = (
        "backfill anchor record — no dispatch performed by this script; "
        "settled status is asserted from DB row data, not verified evidence"
    )

    existing = get_anchor(canonical)
    if existing:
        return {
            "action": "skipped_existing",
            "uetr": canonical,
            "koreId": kore_id,
            "transactionId": txn_id,
            "state": existing.get("state"),
            "truthNote": truth_note,
        }

    creds_ok = citibank_credentials_configured()
    state = STATE_BACKFILL_ANCHORED if creds_ok else STATE_CREDENTIALS_PENDING

    if dry_run:
        return {
            "action": "would_anchor",
            "uetr": canonical,
            "koreId": kore_id,
            "transactionId": txn_id,
            "state": state,
            "credentialsReady": creds_ok,
            "truthNote": truth_note,
        }

    record = register_dispatch_anchor(
        canonical=canonical,
        transaction_id=txn_id,
        kore_id=kore_id,
        channel="GLOBAL_SETTLED_BACKFILL",
        state=state,
        credentials_ready=creds_ok,
    )
    return {
        "action": "anchored",
        "uetr": canonical,
        "koreId": kore_id,
        "transactionId": txn_id,
        "state": record.get("state"),
        "credentialsReady": record.get("credentialsReady"),
        "uetrPortalVisible": record.get("uetrPortalVisible"),
        "truthNote": truth_note,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Anchor settled transactions globally")
    parser.add_argument(
        "--dry-run", action="store_true", help="Log only; no registry writes"
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="Max rows to process (0=all)"
    )
    args = parser.parse_args()

    conn_str = _resolve_pg_connection()
    if not conn_str:
        _log(
            "error",
            message="PostgreSQL connection required",
            triedKeys=list(_PG_SECRET_KEYS),
        )
        return 1

    _bootstrap_runtime_secrets()
    os.environ["KORENET_SKIP_PG_SCHEMA_ON_BOOT"] = "1"
    _ensure_scaffold_schema()

    from korenet_infrastructure.persistence.sync_ledger_schema import (
        sync_ledger_database_name,
    )

    db_name = sync_ledger_database_name()
    conn = _sql_connect(conn_str, database=db_name)
    try:
        rows = _fetch_settled_transactions(conn)
    finally:
        conn.close()

    if args.limit > 0:
        rows = rows[: args.limit]

    _log(
        "anchor_run_started",
        database=db_name,
        settledCandidates=len(rows),
        dryRun=args.dry_run,
    )

    summary = {"anchored": 0, "skipped_existing": 0, "would_anchor": 0, "errors": 0}
    for row in rows:
        try:
            result = _anchor_row(row, dry_run=args.dry_run)
            action = result.get("action", "unknown")
            summary[action] = summary.get(action, 0) + 1
            _log("settled_transaction_anchor", **result)
        except Exception as exc:
            summary["errors"] += 1
            _log(
                "anchor_error",
                uetr=row.get("uetr"),
                koreId=row.get("kore_id"),
                transactionId=row.get("transaction_id"),
                error=str(exc),
            )

    _log("anchor_run_complete", **summary)
    return 0 if summary["errors"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())

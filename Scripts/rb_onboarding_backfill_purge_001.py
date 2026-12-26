#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-ONBOARDING-BACKFILL-PURGE-001 — purge internal onboarding backfill/seed rows.

Dispatched by the runbook executor (Tools/runbook-executor). Reads its inputs from
the standard environment-variable contract:

    KORENET_RUNBOOK_ID            -> must equal "RB-ONBOARDING-BACKFILL-PURGE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in structured output)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

What it does:
  Deletes onboarding application rows (and their child/telemetry rows) that were
  programmatically seeded by internal sovereign-stack machinery — backfill,
  activation, self-onboarding and test submitters — NOT genuine external
  institutions. Targets [fabric].[bank_applications] and [fabric].[entity_applications].

Safety contract (fail-closed):
  * DRY-RUN by DEFAULT. A live delete only runs when parameters carry
    {"execute": true}.
  * The confirmation phrase must match exactly or the script exits non-zero
    before touching the database.
  * Eligibility is internal-submitter-ONLY. A row is eligible ONLY if its
    submitter email is in the internal denylist, is a "@korenet.cloud" address,
    or is a process name with no "@". If ANY eligible row carries an EXTERNAL
    email domain, the runbook ABORTS (fail-closed) — no genuine applicant can be
    deleted. Rows whose submitter email carries trailing whitespace are never
    eligible (DATALENGTH/RTRIM guard) — whitespace-padded lookalikes cannot
    smuggle an external address past the domain check.
  * Deletes are wrapped in a single transaction with in-transaction count
    verification; any mismatch rolls back.
  * Idempotent: re-running after a successful purge affects 0 rows.
  * REFERENCE/OPERATIONAL onboarding data ONLY. No payment, settlement, ledger,
    nostro, or treasury state is touched. movesMoney=false.

Database access:
  Azure SQL (KoreNetProd) only, via Scripts/_sql_env — KORENET_SQL_CONNECTION_STRING
  or the standard _sql_env resolution chain (Key Vault / Workload Identity injected
  into the executor environment). Fails closed if absent. PostgreSQL is retired:
  any pg-style connection input is refused.

Parameters (all optional):
  execute (bool)          : perform the live delete. Default False (dry-run).
  expectedBank (int)      : expected eligible bank_applications count (guard).
  expectedEntity (int)    : expected eligible entity_applications count (guard).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

DATABASE = "KoreNetProd"

import pathlib as _sqle_plib
import sys as _sqle_sys

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-ONBOARDING-BACKFILL-PURGE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

INTERNAL_SUBMITTERS = (
    "sovereign_stack_override_backfill",
    "api_access_credentials_application",
    "sovereign_global_activations",
    "sovereign-stack@korenet.cloud",
    "retry-test",
)
INTERNAL_EMAIL_DOMAIN = "@korenet.cloud"

TARGETS = {
    "bank_applications": "SubmittedByEmail",
    "entity_applications": "SubmittedByEmail",
}
IDCOL = "ApplicationId"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(report: dict) -> None:
    print(json.dumps(report, indent=2, default=str))


def _truthy(value) -> bool:
    return value is True or str(value).strip().lower() in {"1", "true", "yes", "on"}


def _connect(readonly: bool):
    cs = (
        os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
        or os.environ.get("SQL_CONNECTION_STRING", "").strip()
        or os.environ.get("FABRIC_DB_CONNECTION_STRING", "").strip()
    )
    if not cs:
        import _sql_env

        cs = _sql_env.try_sql_connection_string()
    if not cs:
        raise RuntimeError("no Azure SQL connection string in environment")
    lowered = cs.lower()
    if lowered.startswith(("postgres://", "postgresql://")) or "host=" in lowered:
        raise RuntimeError(
            "PostgreSQL is retired — refusing pg-style connection input; "
            "provide an Azure SQL connstring (Server=...;Database=...)"
        )
    import _sql_env

    conn = _sql_env.connect(cs)
    if readonly:
        conn.set_session(readonly=True, autocommit=True)
    else:
        conn.autocommit = False
    return conn


def _eligible_predicate(col: str):
    marks = ",".join(["?"] * len(INTERNAL_SUBMITTERS))
    sql = (
        f"(lower([{col}]) IN ({marks}) "
        f"OR lower([{col}]) LIKE ? OR [{col}] NOT LIKE ?) "
        f"AND DATALENGTH([{col}]) = DATALENGTH(RTRIM([{col}]))"
    )
    args = list(INTERNAL_SUBMITTERS) + [f"%{INTERNAL_EMAIL_DOMAIN}", "%@%"]
    return sql, args


def _in_clause(ids) -> str:
    return "(" + ",".join("?" for _ in ids) + ")"


def _fk_children(cur, table: str):
    cur.execute(
        """
        SELECT SCHEMA_NAME(child.schema_id), child.name, col.name
        FROM sys.foreign_key_columns fkc
        JOIN sys.tables child ON child.object_id = fkc.parent_object_id
        JOIN sys.columns col ON col.object_id = child.object_id AND col.column_id = fkc.parent_column_id
        JOIN sys.tables parent ON parent.object_id = fkc.referenced_object_id
        WHERE SCHEMA_NAME(parent.schema_id) + '.' + parent.name = ?
        """,
        (f"fabric.{table}",),
    )
    return [(r[0], r[1], r[2]) for r in cur.fetchall()]


def _appid_column_tables(cur):
    """Tables with an ApplicationId column but possibly no declared FK (orphan sweep)."""
    cur.execute(
        """
        SELECT TABLE_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND LOWER(COLUMN_NAME) = 'applicationid'
        """,
        ("fabric",),
    )
    return [(r[0], r[1]) for r in cur.fetchall()]


def _tbl(name: str) -> str:
    return f"[fabric].[{name}]"


def _run_dryrun(expected: dict) -> dict:
    conn = _connect(readonly=True)
    cur = conn.cursor()
    report = {"stage": "dry-run", "targets": {}, "abort": False, "reasons": []}
    try:
        for table, scol in TARGETS.items():
            pred, args = _eligible_predicate(scol)
            cur.execute(f"SELECT COUNT(*) FROM {_tbl(table)}")
            total = cur.fetchone()[0]
            cur.execute(f"SELECT COUNT(*) FROM {_tbl(table)} WHERE {pred}", args)
            eligible = cur.fetchone()[0]
            cur.execute(
                f"SELECT COUNT(*) FROM {_tbl(table)} WHERE {pred} "
                f"AND [{scol}] LIKE ? AND lower([{scol}]) NOT LIKE ?",
                args + ["%@%", f"%{INTERNAL_EMAIL_DOMAIN}"],
            )
            external = cur.fetchone()[0]
            exp = expected.get(table)
            report["targets"][table] = {
                "totalRows": total,
                "eligibleToPurge": eligible,
                "expected": exp,
                "externalDomainInEligible": external,
            }
            if external != 0:
                report["abort"] = True
                report["reasons"].append(
                    f"{table}: {external} eligible rows have EXTERNAL email domain"
                )
            if exp is not None and eligible != exp:
                report["abort"] = True
                report["reasons"].append(
                    f"{table}: eligible {eligible} != expected {exp}"
                )
    finally:
        conn.close()
    return report


def _run_delete(expected: dict) -> dict:
    conn = _connect(readonly=False)
    cur = conn.cursor()
    result = {"stage": "delete", "deleted": {}, "committed": False}
    try:
        # collect eligible ids per target and enforce external-domain + count guards
        purge_ids = {}
        for table, scol in TARGETS.items():
            pred, args = _eligible_predicate(scol)
            cur.execute(
                f"SELECT COUNT(*) FROM {_tbl(table)} WHERE {pred} "
                f"AND [{scol}] LIKE ? AND lower([{scol}]) NOT LIKE ?",
                args + ["%@%", f"%{INTERNAL_EMAIL_DOMAIN}"],
            )
            if cur.fetchone()[0] != 0:
                raise RuntimeError(
                    f"{table}: eligible set contains EXTERNAL email domain — aborting"
                )
            cur.execute(f"SELECT [{IDCOL}] FROM {_tbl(table)} WHERE {pred}", args)
            ids = [r[0] for r in cur.fetchall()]
            exp = expected.get(table)
            if exp is not None and len(ids) != exp:
                raise RuntimeError(
                    f"{table}: eligible {len(ids)} != expected {exp} — aborting"
                )
            purge_ids[table] = ids

        all_ids = [i for ids in purge_ids.values() for i in ids]

        # delete declared-FK children first, scoped to eligible ids via OPENJSON id sets
        for table, ids in purge_ids.items():
            if not ids:
                continue
            for _schema, ch_table, fk_col in _fk_children(cur, table):
                cur.execute(
                    f"DELETE FROM [fabric].[{ch_table}] WHERE [{fk_col}] IN "
                    "(SELECT [value] FROM OPENJSON(?))",
                    (json.dumps(ids),),
                )
                if cur.rowcount:
                    result["deleted"][f"{ch_table}[{fk_col}]"] = cur.rowcount

        # orphan sweep: any table with an ApplicationId column (no declared FK), scoped to ids
        if all_ids:
            for tbl, col in _appid_column_tables(cur):
                if tbl in TARGETS:
                    continue
                cur.execute(
                    f"DELETE FROM [fabric].[{tbl}] WHERE [{col}] IN "
                    "(SELECT [value] FROM OPENJSON(?))",
                    (json.dumps(all_ids),),
                )
                if cur.rowcount:
                    result["deleted"][f"{tbl}[{col}](sweep)"] = cur.rowcount

        # delete parents and verify counts
        for table, ids in purge_ids.items():
            cur.execute(
                f"DELETE FROM {_tbl(table)} WHERE [{IDCOL}] IN "
                "(SELECT [value] FROM OPENJSON(?))",
                (json.dumps(ids),),
            )
            pc = cur.rowcount
            result["deleted"][table] = pc
            if pc != len(ids):
                raise RuntimeError(
                    f"{table}: deleted {pc} != selected {len(ids)} — aborting"
                )

        # in-transaction post-check: no eligible parents remain
        for table, scol in TARGETS.items():
            pred, args = _eligible_predicate(scol)
            cur.execute(f"SELECT COUNT(*) FROM {_tbl(table)} WHERE {pred}", args)
            if cur.fetchone()[0] != 0:
                raise RuntimeError(
                    f"{table}: eligible rows remain after delete — aborting"
                )

        conn.commit()
        result["committed"] = True
    except Exception as exc:
        conn.rollback()
        result["error"] = str(exc)
    finally:
        conn.close()
    return result


def main() -> int:
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    rid = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}") or "{}")
    except json.JSONDecodeError as exc:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "FAILED",
                "reason": f"KORENET_RUNBOOK_PARAMETERS is not valid JSON: {exc}",
                "timestamp": _utcnow(),
            }
        )
        return 2

    if rid != RUNBOOK_ID:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "REJECTED",
                "reason": f"runbook id mismatch: got '{rid}'",
                "timestamp": _utcnow(),
            }
        )
        return 3
    if phrase != EXPECTED_PHRASE:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "REJECTED",
                "reason": "confirmation phrase mismatch",
                "timestamp": _utcnow(),
            }
        )
        return 3

    expected = {}
    if params.get("expectedBank") is not None:
        expected["bank_applications"] = int(params["expectedBank"])
    if params.get("expectedEntity") is not None:
        expected["entity_applications"] = int(params["expectedEntity"])

    execute = _truthy(params.get("execute"))

    try:
        dry = _run_dryrun(expected)
    except Exception as exc:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "FAILED",
                "reason": f"dry-run failed: {exc}",
                "timestamp": _utcnow(),
            }
        )
        return 4

    if dry["abort"]:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "ABORTED",
                "dryRun": dry,
                "timestamp": _utcnow(),
            }
        )
        return 5

    if not execute:
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "DRY_RUN_OK",
                "note": 'no rows deleted; pass {"execute": true} to purge',
                "dryRun": dry,
                "timestamp": _utcnow(),
            }
        )
        return 0

    delete = _run_delete(expected)
    if not delete.get("committed"):
        _emit(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": corr,
                "status": "FAILED",
                "dryRun": dry,
                "delete": delete,
                "timestamp": _utcnow(),
            }
        )
        return 6

    _emit(
        {
            "runbookId": RUNBOOK_ID,
            "correlationId": corr,
            "status": "NOT_EVIDENCED",
            "dryRun": dry,
            "delete": delete,
            "timestamp": _utcnow(),
        }
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

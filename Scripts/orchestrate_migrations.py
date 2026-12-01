#!/usr/bin/env python3
"""Orchestrate KoreNet Azure SQL migrations in dependency order.

Applies migrations registered in
``korenet_infrastructure/persistence/migrations`` against the consolidated
``KoreNetProd`` Azure SQL database. PostgreSQL is retired: each former logical
database is now a *schema* inside the single database (``fabric``,
``entities``, ``persistence``, ``crm``, ... — see ``TARGET_SCHEMA`` in each
module), so a single connection string serves every ``TARGET_DATABASE``.

Dependency order:

  1. Fabric schema          (fabric)      — shared ledger / audit
  2. Module schemas in order (persistence, onboarding, topology, swift, ...)
  3. Entities schema        (entities)    — depends on Fabric
  4. Citibank NY backfill   (fabric)      — depends on Entities

The orchestrator opens one pyodbc connection per logical target (all resolve
to the same physical database), executes each pending revision inside a
transaction, and records the revision in ``fabric.__ef_migrations_history``
so re-runs are idempotent.

Failure modes:

  * Missing ``pyodbc`` ⇒ fail-closed with a clear message (no SQLite
    fallback — per the KoreNet "no in-cluster pods / no SQLite fallback"
    policy).
  * Missing connection string ⇒ fail-closed.  The connection string is
    sourced from ``KORENET_SQL_CONNECTION_STRING`` /
    ``AZURE_SQL_CONNECTION_STRING`` / ``SQL_CONNECTION_STRING`` which in turn
    come from the ``koreconfigsa`` Azure Key Vault via workload-identity at
    deploy time.
  * Any statement failure ⇒ rollback the per-revision transaction and
    abort the run.  No partial migrations are recorded.

Invocation:

    python Scripts/orchestrate_migrations.py             # apply all
    python Scripts/orchestrate_migrations.py --dry-run   # print plan only
    python Scripts/orchestrate_migrations.py --target entities
    python Scripts/orchestrate_migrations.py --rollback 20260523000002_AddCitibankNySovereignOverrideBackfill
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def _load_migrations() -> List[Dict[str, Any]]:
    """Load migrations registry without pulling sovereign package side-effects."""
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_isolated",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    if pkg_spec is None or pkg_spec.loader is None:
        raise RuntimeError(f"Could not load migrations package at {pkg_dir}")
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_isolated"] = pkg
    pkg_spec.loader.exec_module(pkg)
    return list(pkg.topological_order())


# Logical DB key ⇒ ordered env vars that may supply a connection string.
# PostgreSQL is retired: every logical target is a schema inside the single
# consolidated KoreNetProd database, so all targets share the same SQL
# connection-string variables.
_SQL_CONN_VARS: Tuple[str, ...] = (
    "KORENET_SQL_CONNECTION_STRING",
    "AZURE_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
)

CONN_STRING_ENV_VARS: Dict[str, Tuple[str, ...]] = {
    "fabric": _SQL_CONN_VARS,
    "entities": _SQL_CONN_VARS,
    "persistence": _SQL_CONN_VARS,
    "onboarding": _SQL_CONN_VARS,
    "topology": _SQL_CONN_VARS,
    "swift": _SQL_CONN_VARS,
    "crm": _SQL_CONN_VARS,
    # Former main KoreNet application DB; under KoreNetProd it maps onto the
    # ``fabric`` schema (same physical database). Kept as a distinct logical
    # target so migration modules still declare their own target.
    "korenet": _SQL_CONN_VARS,
}

# pyodbc/ODBC errors can embed the whole connection string (e.g. on login or
# DNS failure), so raw exception text can carry the database password into
# logs and evidence. Cover both ADO ``Password=``/``PWD=`` pairs and URI
# user:pass@ forms (legacy postgres:// and sqlserver:// alike).
_SECRET_RE = re.compile(r"(?i)\b(password|pwd)\s*=\s*('[^']*'|\"[^\"]*\"|[^\s;'\"]+)")
_URI_SECRET_RE = re.compile(
    r"(?i)((?:postgres(?:ql)?|sqlserver|mssql|jdbc:sqlserver)://[^:/\s]+:)([^@/\s]+)(@)"
)

# Consolidated physical database every logical target must resolve to.
# ``KORENET_SQL_DATABASE`` overrides for non-prod consolidated databases.
CONSOLIDATED_DATABASE_DEFAULT = "KoreNetProd"
EXPECTED_PHYSICAL_DATABASE: Dict[str, str] = {
    target: CONSOLIDATED_DATABASE_DEFAULT for target in CONN_STRING_ENV_VARS
}


def redact_secrets(text: str) -> str:
    redacted = _SECRET_RE.sub(r"\1=***REDACTED***", text)
    return _URI_SECRET_RE.sub(r"\1***REDACTED***\3", redacted)


def expected_physical_database(target: str) -> str:
    """The single consolidated database a logical target must resolve to."""
    return (
        os.environ.get("KORENET_SQL_DATABASE", "").strip()
        or EXPECTED_PHYSICAL_DATABASE.get(target)
        or CONSOLIDATED_DATABASE_DEFAULT
    )


def _dbname_of(conn_string: str) -> Optional[str]:
    """Best-effort database name from an ADO keyword string or SQL URI."""
    s = (conn_string or "").strip()
    if not s:
        return None
    lowered = s.lower()
    if lowered.startswith(("mssql://", "sqlserver://", "jdbc:sqlserver://")):
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(s.replace("jdbc:sqlserver://", "sqlserver://", 1))
        path_db = (parsed.path or "").lstrip("/").split("/")[0]
        if path_db:
            return path_db
        qs = parse_qs(parsed.query)
        for key in ("database", "initial catalog"):
            if qs.get(key):
                return qs[key][0]
        return None
    # ADO / ODBC semicolon Key=Value string.
    for pair in s.split(";"):
        key, sep, value = pair.partition("=")
        if not sep:
            continue
        if key.strip().lower() in ("database", "initial catalog", "db"):
            return value.strip() or None
    return None


def assert_expected_database(
    target: str, conn_string: str, *, source_env_var: str
) -> None:
    """Fail closed when a logical target resolves to the wrong physical database.

    Every target shares the consolidated connection string. Without this check
    a mis-pointed string silently applies migrations to the wrong database —
    which under consolidation means stamping every schema into the wrong DB
    with no error.
    """
    expected = expected_physical_database(target)
    if not expected:
        return
    actual = _dbname_of(conn_string)
    if actual is None or actual.lower() == expected.lower():
        return
    raise RuntimeError(
        f"Refusing to run '{target}' migrations against database {actual!r}: "
        f"expected {expected!r}. The connection string came from {source_env_var}. "
        f"Point it at the consolidated database or set KORENET_SQL_DATABASE."
    )


def resolve_conn_string(target: str) -> Optional[str]:
    env_keys = CONN_STRING_ENV_VARS.get(target, _SQL_CONN_VARS)
    for key in env_keys:
        v = os.environ.get(key)
        if v:
            assert_expected_database(target, v, source_env_var=key)
            return v
    return None


class MigrationOrchestrator:
    """Apply pending migrations in dependency order."""

    PRODUCT_VERSION = "korenet.persistence.migrations/7.7.7"
    # Single shared history table in the v001 TARGET_SCHEMA (fabric).
    HISTORY_SCHEMA = "fabric"
    HISTORY_TABLE = f"{HISTORY_SCHEMA}.__ef_migrations_history"

    def __init__(
        self,
        *,
        dry_run: bool = False,
        only_target: Optional[str] = None,
        rollback_revision: Optional[str] = None,
        max_parallel_targets: int = 4,
    ) -> None:
        self.dry_run = dry_run
        self.only_target = only_target
        self.rollback_revision = rollback_revision
        self.max_parallel_targets = max_parallel_targets
        self._migrations = _load_migrations()
        self._pyodbc_connect = self._import_pyodbc() if not dry_run else None

    @staticmethod
    def _import_pyodbc():
        try:
            from korenet_infrastructure.persistence.sync_ledger_schema import (
                pyodbc_connect,
            )

            return pyodbc_connect
        except ImportError as exc:  # pragma: no cover - environment-dependent
            raise RuntimeError(
                "pyodbc is required to apply migrations against Azure SQL.  "
                "Install pyodbc (+ an ODBC Driver for SQL Server) or use "
                "--dry-run.  Per KoreNet policy, no SQLite fallback is "
                "permitted."
            ) from exc

    def planned_revisions(self) -> List[Dict[str, Any]]:
        if self.rollback_revision:
            for m in reversed(self._migrations):
                if m["revision"] == self.rollback_revision:
                    return [m]
            raise ValueError(
                f"Rollback revision {self.rollback_revision!r} not in registry"
            )
        if self.only_target:
            return [
                m for m in self._migrations if m["target_database"] == self.only_target
            ]
        return list(self._migrations)

    def group_by_phase(
        self, revisions: List[Dict[str, Any]]
    ) -> List[Tuple[str, List[Dict[str, Any]]]]:
        """Group revisions into orchestrator phases.

        Phase 1 — fabric schema bootstrap + base
        Phase 2 — module schemas (entities, etc.)
        Phase 3 — fabric schema seeds / backfills (depend on entities)
        """
        phases: Dict[str, List[Dict[str, Any]]] = {
            "fabric_base": [],
            "module_parallel": [],
            "fabric_seed": [],
        }
        for m in revisions:
            target = m["target_database"]
            depends_on = m.get("depends_on") or ()
            if target == "fabric" and not depends_on:
                phases["fabric_base"].append(m)
            elif target == "fabric":
                phases["fabric_seed"].append(m)
            else:
                phases["module_parallel"].append(m)
        ordered_phases: List[Tuple[str, List[Dict[str, Any]]]] = []
        if phases["fabric_base"]:
            ordered_phases.append(("fabric_base", phases["fabric_base"]))
        if phases["module_parallel"]:
            ordered_phases.append(("module_parallel", phases["module_parallel"]))
        if phases["fabric_seed"]:
            ordered_phases.append(("fabric_seed", phases["fabric_seed"]))
        return ordered_phases

    def apply_revision(self, migration: Dict[str, Any]) -> Dict[str, Any]:
        revision = migration["revision"]
        target = migration["target_database"]
        statements = (
            migration["module"].down()
            if self.rollback_revision
            else migration["module"].up()
        )
        info = {
            "revision": revision,
            "target_database": target,
            "description": migration["description"],
            "statements": len(statements),
            "dry_run": self.dry_run,
            "rollback": bool(self.rollback_revision),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "status": "PENDING",
        }
        if self.dry_run:
            info["status"] = "PLANNED"
            info["completed_at"] = datetime.now(timezone.utc).isoformat()
            return info

        conn_string = resolve_conn_string(target)
        if not conn_string:
            info["status"] = "ABORTED_NO_CONN_STRING"
            info["error"] = (
                f"No connection string found for target={target}. "
                f"Set one of: {list(CONN_STRING_ENV_VARS.get(target, ()))}"
            )
            info["completed_at"] = datetime.now(timezone.utc).isoformat()
            return info

        connect = self._pyodbc_connect
        assert connect is not None
        start = time.time()
        conn = None
        try:
            # A string without a database would otherwise open the connector
            # default (KoreNetProd) instead of the database the guard checked.
            conn = connect(conn_string, database=expected_physical_database(target))
            conn.autocommit = False
            cur = conn.cursor()
            try:
                self._ensure_history_table(cur)
                if self.rollback_revision:
                    if not self._is_applied(cur, revision):
                        conn.rollback()
                        info["status"] = "SKIPPED_NOT_APPLIED"
                        return info
                else:
                    if self._is_applied(cur, revision):
                        conn.rollback()
                        info["status"] = "ALREADY_APPLIED"
                        return info
                for stmt in statements:
                    cur.execute(stmt)
                if self.rollback_revision:
                    cur.execute(
                        f"DELETE FROM {self.HISTORY_TABLE} " "WHERE migration_id = ?",
                        (revision,),
                    )
                else:
                    cur.execute(
                        f"IF NOT EXISTS (SELECT 1 FROM {self.HISTORY_TABLE} "
                        "WHERE migration_id = ?) "
                        f"INSERT INTO {self.HISTORY_TABLE} "
                        "(migration_id, product_version, applied_at) "
                        "VALUES (?, ?, SYSDATETIMEOFFSET())",
                        (revision, revision, self.PRODUCT_VERSION),
                    )
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:  # noqa: BLE001 - best-effort rollback
                    pass
                raise
            finally:
                cur.close()
            info["status"] = "ROLLED_BACK" if self.rollback_revision else "COMPLETE"
        except Exception as exc:  # noqa: BLE001
            info["status"] = "FAILED"
            info["error"] = redact_secrets(str(exc))
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:  # noqa: BLE001 - best-effort close
                    pass
            info["completed_at"] = datetime.now(timezone.utc).isoformat()
            info["duration_seconds"] = round(time.time() - start, 3)
        return info

    def _ensure_history_table(self, cur) -> None:
        cur.execute(
            f"""
            IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{self.HISTORY_SCHEMA}')
                EXEC(N'CREATE SCHEMA {self.HISTORY_SCHEMA}')
            """
        )
        cur.execute(
            f"""
            IF OBJECT_ID(N'{self.HISTORY_TABLE}', 'U') IS NULL
            CREATE TABLE {self.HISTORY_TABLE} (
                migration_id    NVARCHAR(150) NOT NULL PRIMARY KEY,
                product_version NVARCHAR(64)  NOT NULL,
                applied_at      DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET()
            )
            """
        )
        # Databases whose history table predates the VARCHAR(64) widening still
        # have a 32-char column, which is narrower than PRODUCT_VERSION and
        # makes every insert fail. The OBJECT_ID guard cannot fix that, so the
        # ALTER runs unconditionally (idempotent in T-SQL).
        cur.execute(
            f"ALTER TABLE {self.HISTORY_TABLE} "
            f"ALTER COLUMN product_version NVARCHAR(64) NOT NULL"
        )

    def _is_applied(self, cur, revision: str) -> bool:
        cur.execute(
            f"SELECT 1 FROM {self.HISTORY_TABLE} WHERE migration_id = ?",
            (revision,),
        )
        return cur.fetchone() is not None

    def run(self) -> Dict[str, Any]:
        plan = self.planned_revisions()
        phases = self.group_by_phase(plan)
        run_summary: Dict[str, Any] = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": self.dry_run,
            "rollback": bool(self.rollback_revision),
            "only_target": self.only_target,
            "phases": [],
            "results": [],
        }
        for phase_name, revisions in phases:
            phase_started = datetime.now(timezone.utc).isoformat()
            phase_results: List[Dict[str, Any]] = []
            # Under consolidation every target is a schema inside the same
            # physical KoreNetProd database and shares one history table, so
            # revisions always run serially — cross-schema parallelism would
            # only add deadlock surface around fabric.__ef_migrations_history
            # for no throughput benefit (there is a single database).
            for m in revisions:
                phase_results.append(self.apply_revision(m))
            failures = [r for r in phase_results if r["status"] == "FAILED"]
            run_summary["results"].extend(phase_results)
            run_summary["phases"].append(
                {
                    "name": phase_name,
                    "started_at": phase_started,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "revisions": [r["revision"] for r in phase_results],
                    "failures": [r["revision"] for r in failures],
                }
            )
            if failures and not self.dry_run:
                run_summary["status"] = "FAILED"
                run_summary["completed_at"] = datetime.now(timezone.utc).isoformat()
                return run_summary
        statuses = {r["status"] for r in run_summary["results"]}
        if "FAILED" in statuses:
            run_summary["status"] = "FAILED"
        elif (
            any(
                r["status"] in ("ABORTED_NO_CONN_STRING",)
                for r in run_summary["results"]
            )
            and not self.dry_run
        ):
            run_summary["status"] = "FAILED"
        elif self.dry_run:
            run_summary["status"] = "DRY_RUN_OK"
        else:
            run_summary["status"] = "COMPLETE"
        run_summary["completed_at"] = datetime.now(timezone.utc).isoformat()
        return run_summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Apply KoreNet Azure SQL migrations in dependency order"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the planned migrations without executing them.",
    )
    parser.add_argument(
        "--target",
        choices=sorted(CONN_STRING_ENV_VARS.keys()),
        help="Only apply migrations whose TARGET_DATABASE matches.",
    )
    parser.add_argument(
        "--rollback",
        metavar="REVISION",
        help="Roll back a single revision (must already be applied).",
    )
    parser.add_argument(
        "--max-parallel-targets",
        type=int,
        default=4,
        help="Deprecated under the consolidated single-database layout; "
        "accepted for backwards compatibility but revisions always run "
        "serially within KoreNetProd.",
    )
    parser.add_argument(
        "--summary-out",
        metavar="PATH",
        help="Write the JSON run summary to this path in addition to stdout.",
    )
    parser.add_argument(
        "--backfill-gfo36",
        action="store_true",
        help="After persistence migrations, backfill GFO-36 party/reference rows.",
    )
    args = parser.parse_args(argv)
    orchestrator = MigrationOrchestrator(
        dry_run=args.dry_run,
        only_target=args.target,
        rollback_revision=args.rollback,
        max_parallel_targets=args.max_parallel_targets,
    )
    summary = orchestrator.run()
    if args.backfill_gfo36 and summary.get("status") == "COMPLETE":
        try:
            scripts_dir = REPO_ROOT / "Scripts"
            if str(scripts_dir) not in sys.path:
                sys.path.insert(0, str(scripts_dir))
            from apply_transactions_party_migration import (
                apply as apply_party_migration,
            )

            summary["backfill_gfo36"] = apply_party_migration(
                use_file=True, backfill=True
            )
        except Exception as exc:  # noqa: BLE001
            summary["backfill_gfo36"] = {"error": redact_secrets(str(exc))}
            summary["status"] = "FAILED"
    text = json.dumps(summary, indent=2)
    print(text)
    if args.summary_out:
        Path(args.summary_out).write_text(text + "\n")
    return 0 if summary.get("status") in ("COMPLETE", "DRY_RUN_OK") else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Orchestrate KoreNet PostgreSQL migrations in dependency order.

Applies migrations registered in
``korenet_infrastructure/persistence/migrations`` against the appropriate
Azure managed PostgreSQL databases (per the ``TARGET_DATABASE`` declared
in each module).

Dependency order:

  1. Fabric DB              (korenet_fabric)      — shared ledger / audit
  2. Module DBs in parallel (persistence, onboarding, topology, swift)
  3. Entities DB            (korenet_entities)    — depends on Fabric
  4. Citibank NY backfill   (Fabric)              — depends on Entities

The orchestrator opens one psycopg2 connection per logical database,
executes each pending revision inside a transaction, and records the
revision in ``__ef_migrations_history`` so re-runs are idempotent.

Failure modes:

  * Missing ``psycopg2`` ⇒ fail-closed with a clear message (no SQLite
    fallback — per the KoreNet "no in-cluster pods / no SQLite fallback"
    policy).
  * Missing connection string ⇒ fail-closed.  Connection strings are
    sourced from env vars (``KORENET_PG_CONNECTION_STRING_<KEY>``) which
    in turn come from the ``koreconfigsa`` Azure Key Vault via
    workload-identity at deploy time.
  * Any statement failure ⇒ rollback the per-revision transaction and
    abort the run.  No partial migrations are recorded.

Invocation:

    python scripts/orchestrate_migrations.py             # apply all
    python scripts/orchestrate_migrations.py --dry-run   # print plan only
    python scripts/orchestrate_migrations.py --target entities
    python scripts/orchestrate_migrations.py --rollback 20260523000002_AddCitibankNySovereignOverrideBackfill
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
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
CONN_STRING_ENV_VARS: Dict[str, Tuple[str, ...]] = {
    "fabric": (
        "KORENET_PG_CONNECTION_STRING_FABRIC",
        "KORENET_FABRIC_PG_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "entities": (
        "KORENET_PG_CONNECTION_STRING_ENTITIES",
        "KORENET_ENTITIES_PG_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "persistence": (
        "KORENET_PG_CONNECTION_STRING_PERSISTENCE",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "onboarding": (
        "KORENET_PG_CONNECTION_STRING_ONBOARDING",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "topology": (
        "KORENET_PG_CONNECTION_STRING_TOPOLOGY",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "swift": (
        "KORENET_PG_CONNECTION_STRING_SWIFT",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    "crm": (
        "KORENET_PG_CONNECTION_STRING_CRM",
        "KORENET_CRM_PG_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
    # Main KoreNet application DB.  In the current deployment this resolves to
    # the same physical database as ``fabric`` (``korenet_fabric``); it is kept
    # as a distinct logical target so the two can diverge onto separate
    # physical databases without changing migration modules.
    "korenet": (
        "KORENET_PG_CONNECTION_STRING_KORENET",
        "KORENET_PG_CONNECTION_STRING",
        "KORENET_KORENET_PG_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ),
}

# .NET connection-string keyword ⇒ libpq (psycopg2) keyword.
_DOTNET_TO_LIBPQ = {
    "host": "host",
    "server": "host",
    "port": "port",
    "database": "dbname",
    "dbname": "dbname",
    "user": "user",
    "user id": "user",
    "userid": "user",
    "username": "user",
    "password": "password",
    "pwd": "password",
    "ssl mode": "sslmode",
    "sslmode": "sslmode",
}
_SSLMODE_VALUES = {
    "require": "require",
    "prefer": "prefer",
    "allow": "allow",
    "disable": "disable",
    "verifyca": "verify-ca",
    "verifyfull": "verify-full",
}

# psycopg2 embeds the whole connection string in some errors (e.g. DNS failure),
# so raw exception text can carry the database password into logs and evidence.
_SECRET_RE = re.compile(r"(?i)\b(password|pwd)\s*=\s*('[^']*'|\"[^\"]*\"|[^\s;'\"]+)")
_POSTGRES_URI_RE = re.compile(
    r"(?i)(postgres(?:ql)?://[^:/\s]+:)([^@/\s]+)(@)"
)


def redact_secrets(text: str) -> str:
    redacted = _SECRET_RE.sub(r"\1=***REDACTED***", text)
    return _POSTGRES_URI_RE.sub(r"\1***REDACTED***\3", redacted)


def normalize_conn_string(raw: str):
    """Normalize a connection string into something psycopg2 accepts.

    * ``postgres(ql)://`` URIs are passed through unchanged (str).
    * .NET / semicolon ``Key=Value`` strings (e.g.
      ``Host=...;Database=...;Username=...;Password=...;Ssl Mode=Require``) are
      converted to a libpq keyword dict, since psycopg2 does not understand
      .NET keywords like ``Ssl Mode`` / ``Username`` / ``Database``.

    Returns either the original str (URI) or a dict of libpq kwargs.
    """
    s = raw.strip()
    if s.lower().startswith(("postgres://", "postgresql://")):
        return s
    if ";" not in s and "=" not in s:
        # bare DSN or already libpq keyword string
        return s
    kwargs: Dict[str, str] = {}
    for segment in s.split(";"):
        segment = segment.strip()
        if not segment or "=" not in segment:
            continue
        key, value = segment.split("=", 1)
        libpq = _DOTNET_TO_LIBPQ.get(key.strip().lower())
        if libpq is None:
            # ignore unmapped .NET-only keys (e.g. Trust Server Certificate,
            # Pooling, Timeout) — they have no libpq equivalent
            continue
        value = value.strip()
        if libpq == "sslmode":
            value = _SSLMODE_VALUES.get(value.lower(), value.lower())
        kwargs[libpq] = value
    return kwargs or s


# Physical database each logical target must resolve to. Only targets whose
# physical database is documented are listed; unlisted targets stay unconstrained
# rather than being pinned to a guess.
#   entities -> v002_add_entities_schema / AddEntitiesSchema.sql headers
#   fabric   -> the CONN_STRING_ENV_VARS note above
#   crm      -> v006_overdraft_facilities, whose tables live in korenet_crm
EXPECTED_PHYSICAL_DATABASE: Dict[str, str] = {
    "entities": "korenet_entities",
    "fabric": "korenet_fabric",
    "crm": "korenet_crm",
}


def _dbname_of(conn_string: str) -> Optional[str]:
    """Best-effort database name from either a libpq URI or .NET keyword string."""
    s = (conn_string or "").strip()
    if s.startswith("postgres://") or s.startswith("postgresql://"):
        from urllib.parse import urlparse

        path = (urlparse(s).path or "").lstrip("/").split("/")[0]
        return path or None
    parsed = normalize_conn_string(s)
    if isinstance(parsed, dict):
        return parsed.get("dbname")
    return None


def assert_expected_database(
    target: str, conn_string: str, *, source_env_var: str
) -> None:
    """Fail closed when a logical target resolves to the wrong physical database.

    Every target falls back to the shared ``KORENET_PG_CONNECTION_STRING``. Without
    this check a missing target-specific variable silently applies that target's
    migrations to whatever the shared string points at - which for ``entities``
    means creating the entities schema in ``postgres`` instead of
    ``korenet_entities``, with no error.
    """
    expected = EXPECTED_PHYSICAL_DATABASE.get(target)
    if not expected:
        return
    actual = _dbname_of(conn_string)
    if actual is None or actual == expected:
        return
    raise RuntimeError(
        f"Refusing to run '{target}' migrations against database {actual!r}: "
        f"expected {expected!r}. The connection string came from {source_env_var}. "
        f"Set the target-specific variable "
        f"({CONN_STRING_ENV_VARS[target][0]}) rather than relying on the shared "
        f"fallback."
    )


def resolve_conn_string(target: str) -> Optional[str]:
    env_keys = CONN_STRING_ENV_VARS.get(target, ())
    for key in env_keys:
        v = os.environ.get(key)
        if v:
            assert_expected_database(target, v, source_env_var=key)
            return v
    return None


class MigrationOrchestrator:
    """Apply pending migrations in dependency order."""

    PRODUCT_VERSION = "korenet.persistence.migrations/7.7.7"
    HISTORY_TABLE = "__ef_migrations_history"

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
        self._psycopg2 = self._import_psycopg2() if not dry_run else None

    @staticmethod
    def _import_psycopg2():
        try:
            import psycopg2  # type: ignore

            return psycopg2
        except ImportError as exc:  # pragma: no cover - environment-dependent
            raise RuntimeError(
                "psycopg2 is required to apply migrations against Azure "
                "PostgreSQL.  Install psycopg2-binary or use --dry-run.  "
                "Per KoreNet policy, no SQLite fallback is permitted."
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

        Phase 1 — Fabric DB bootstrap + base
        Phase 2 — Module DBs in parallel (entities, etc.)
        Phase 3 — Fabric DB seeds / backfills (depend on entities)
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

        psycopg2 = self._psycopg2
        assert psycopg2 is not None
        start = time.time()
        connect_arg = normalize_conn_string(conn_string)
        try:
            conn_ctx = (
                psycopg2.connect(**connect_arg)
                if isinstance(connect_arg, dict)
                else psycopg2.connect(connect_arg)
            )
            with conn_ctx as conn:
                conn.autocommit = False
                with conn.cursor() as cur:
                    self._ensure_history_table(cur)
                    if self.rollback_revision:
                        if not self._is_applied(cur, revision):
                            info["status"] = "SKIPPED_NOT_APPLIED"
                            info["completed_at"] = datetime.now(
                                timezone.utc
                            ).isoformat()
                            return info
                    else:
                        if self._is_applied(cur, revision):
                            info["status"] = "ALREADY_APPLIED"
                            info["completed_at"] = datetime.now(
                                timezone.utc
                            ).isoformat()
                            return info
                    for stmt in statements:
                        cur.execute(stmt)
                    if self.rollback_revision:
                        cur.execute(
                            f"DELETE FROM {self.HISTORY_TABLE} "
                            "WHERE migration_id = %s",
                            (revision,),
                        )
                    else:
                        cur.execute(
                            f"INSERT INTO {self.HISTORY_TABLE} "
                            "(migration_id, product_version, applied_at) "
                            "VALUES (%s, %s, NOW()) "
                            "ON CONFLICT (migration_id) DO NOTHING",
                            (revision, self.PRODUCT_VERSION),
                        )
                conn.commit()
            info["status"] = "ROLLED_BACK" if self.rollback_revision else "COMPLETE"
        except Exception as exc:  # noqa: BLE001
            info["status"] = "FAILED"
            info["error"] = redact_secrets(str(exc))
        finally:
            info["completed_at"] = datetime.now(timezone.utc).isoformat()
            info["duration_seconds"] = round(time.time() - start, 3)
        return info

    def _ensure_history_table(self, cur) -> None:
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {self.HISTORY_TABLE} (
                migration_id    VARCHAR(150) NOT NULL PRIMARY KEY,
                product_version VARCHAR(64)  NOT NULL,
                applied_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
            )
            """)
        # Databases whose history table predates the VARCHAR(64) widening still
        # have a 32-char column, which is narrower than PRODUCT_VERSION and makes
        # every insert fail with 22001. CREATE TABLE IF NOT EXISTS cannot fix that.
        cur.execute(
            f"ALTER TABLE {self.HISTORY_TABLE} "
            f"ALTER COLUMN product_version TYPE VARCHAR(64)"
        )

    def _is_applied(self, cur, revision: str) -> bool:
        cur.execute(
            f"SELECT 1 FROM {self.HISTORY_TABLE} WHERE migration_id = %s",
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
            if (
                phase_name == "module_parallel"
                and len(revisions) > 1
                and not self.dry_run
            ):
                # Parallelise across targets, never within one. Two revisions for
                # the same database both run CREATE TABLE IF NOT EXISTS on the
                # history table, which is not race-safe in PostgreSQL, and
                # intra-target order must be preserved anyway.
                by_target: Dict[str, List[Dict[str, Any]]] = {}
                for m in revisions:
                    by_target.setdefault(m["target_database"], []).append(m)

                def run_group(group: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
                    return [self.apply_revision(m) for m in group]

                with ThreadPoolExecutor(
                    max_workers=max(1, min(self.max_parallel_targets, len(by_target)))
                ) as pool:
                    futures = {pool.submit(run_group, g): t for t, g in by_target.items()}
                    for fut in as_completed(futures):
                        phase_results.extend(fut.result())
            else:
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
        description="Apply KoreNet PostgreSQL migrations in dependency order"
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
        help="Max parallel workers for the module_parallel phase.",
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

#!/usr/bin/env python3
"""RETIRED (PostgreSQL): restore drill for the pre-cutover PostgreSQL estate.

The consolidated authority is KoreNetProd (Azure SQL), whose restore posture is
Azure SQL PITR/LTR and bacpac export — not pg_dump/pg_restore. This script is
retained for provenance and cannot run: its guards reject every non-PG DSN and
there is no PostgreSQL source left. A SQL Server restore drill is a separate
tool (bacpac import into an isolated database + reconciliation).

Restore drill for KoreNet critical PostgreSQL stores — DRY-RUN BY DEFAULT.

Exercises a restore of a declared critical store into an ISOLATED target database,
reconciles row counts against the source, and emits machine-readable evidence
carrying a correlationId.

What this script will NOT do, by construction:

  * It will not restore into production. A target that resolves to a production
    host or a production database name is refused before any work is planned.
  * It will not write to the source. The source is opened READ ONLY and is only
    ever read (table list, row counts) or dumped.
  * It will not do anything at all without ``--execute``. The default mode is a
    plan that touches nothing and can never report a passing verdict.
  * It will not claim an RPO/RTO was met while those targets are undeclared.

Usage (plan only — safe):

    python Scripts/dr/restore_drill.py \
        --store korenet_fabric \
        --source-dsn-env DR_SOURCE_DSN \
        --target-dsn-env DR_TARGET_DSN

Usage (owner-gated, isolated target only):

    python Scripts/dr/restore_drill.py ... --execute

Connection strings are read from environment variables, never from arguments, so
they cannot land in shell history or a process listing. Passwords are never
parsed, logged or emitted; only user@host:port/database is recorded.

Exit codes:
    0  plan produced, or drill executed and reconciled clean
    2  invalid invocation / unparseable connection string
    3  a safety guard refused the target
    4  drill executed but reconciliation failed
    5  drill could not run (missing tool or driver)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence
from urllib.parse import unquote, urlsplit

SCRIPT_DIR = Path(__file__).resolve().parent
DECLARATION_PATH = SCRIPT_DIR / "rpo_rto_declaration.json"

EVENT_TYPE = "dr.restore.drill"
SOURCE_NAME = "Scripts/dr/restore_drill.py"

#: A drill target database name must start with this. A positive marker is far
#: harder to satisfy by accident than a deny-list is to evade.
REQUIRED_TARGET_DB_PREFIX = "drill_"

#: Substrings that identify a production host. Matched case-insensitively.
PRODUCTION_HOST_MARKERS: tuple[str, ...] = (
    "korenetprog",
    "korenetprod",
    "korenet-prod",
    "korenet-postgresql",
    "korenet-db",
    "prod",
    "production",
    "live",
)

#: Database names observed on the production server. Never a valid drill target.
PRODUCTION_DATABASE_NAMES: frozenset[str] = frozenset(
    {
        "blockscout",
        "koreops",
        "korenet_crm",
        "korenet_fabric",
        "korenet_gssc",
        "korenet_ledger",
        "korenet_ledger_finality",
        "korenet_payments",
        "korenet_persistence",
        "korenet_sovereign",
        "mlg_anomaly_hunt",
        "postgres",
    }
)

AZURE_PG_SUFFIX = ".postgres.database.azure.com"


class DrillConfigError(ValueError):
    """Raised when an invocation or connection string cannot be used."""


@dataclass(frozen=True)
class Endpoint:
    """A PostgreSQL endpoint with the password deliberately discarded."""

    host: str
    port: int
    database: str
    user: str

    @property
    def label(self) -> str:
        user = self.user or "<unset>"
        return f"{user}@{self.host}:{self.port}/{self.database}"


@dataclass
class Guard:
    name: str
    passed: bool
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "guard": self.name,
            "result": "PASS" if self.passed else "REFUSE",
            "detail": self.detail,
        }


@dataclass
class TableCount:
    schema: str
    table: str
    source_rows: int | None = None
    target_rows: int | None = None

    @property
    def qualified(self) -> str:
        return f"{self.schema}.{self.table}"

    @property
    def matched(self) -> bool:
        return (
            self.source_rows is not None
            and self.target_rows is not None
            and self.source_rows == self.target_rows
        )

    def as_dict(self) -> dict[str, Any]:
        delta: int | None = None
        if self.source_rows is not None and self.target_rows is not None:
            delta = self.target_rows - self.source_rows
        return {
            "schema": self.schema,
            "table": self.table,
            "sourceRows": self.source_rows,
            "targetRows": self.target_rows,
            "delta": delta,
            "matched": self.matched,
        }


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def log(severity: str, message: str, correlation_id: str, **extra: Any) -> None:
    """Structured log line on stderr. Evidence goes to stdout, logs do not."""
    record = {
        "timestamp": utcnow(),
        "severity": severity,
        "source": SOURCE_NAME,
        "correlationId": correlation_id,
        "message": message,
        **extra,
    }
    print(json.dumps(record, default=str), file=sys.stderr)


def _lookup(raw: str, *keys: str) -> str:
    """Pull a key's value out of a libpq / ADO-style connection string.

    Deliberately regex-based rather than a full parse so that the password —
    which may contain separators — is never tokenised or held.
    """
    for key in keys:
        match = re.search(rf"(?:^|[;\s]){key}\s*=\s*([^;\s]+)", raw, re.IGNORECASE)
        if match:
            return match.group(1).strip().strip("'\"")
    return ""


def parse_dsn(dsn: str | None) -> Endpoint:
    raw = (dsn or "").strip()
    if not raw:
        raise DrillConfigError("connection string is empty")

    if "://" in raw:
        parts = urlsplit(raw)
        if parts.scheme not in {"postgres", "postgresql"}:
            raise DrillConfigError(f"unsupported connection scheme '{parts.scheme}'")
        host = parts.hostname or ""
        port = parts.port or 5432
        database = unquote((parts.path or "").lstrip("/")).split("?", 1)[0]
        user = unquote(parts.username or "")
    else:
        host = _lookup(raw, "host", "server")
        database = _lookup(raw, "dbname", "database")
        user = _lookup(raw, "user", "username", "user id", "userid")
        port_text = _lookup(raw, "port") or "5432"
        try:
            port = int(port_text)
        except ValueError as exc:
            raise DrillConfigError(f"port '{port_text}' is not an integer") from exc

    if not host:
        raise DrillConfigError("connection string declares no host")
    if not database:
        raise DrillConfigError("connection string declares no database")
    return Endpoint(host=host.lower(), port=port, database=database, user=user)


def _is_production_host(host: str) -> tuple[bool, str]:
    lowered = host.lower()
    for marker in PRODUCTION_HOST_MARKERS:
        if marker in lowered:
            return True, f"host contains production marker '{marker}'"
    if lowered.endswith(AZURE_PG_SUFFIX):
        server = lowered[: -len(AZURE_PG_SUFFIX)]
        if "drill" not in server:
            return True, (
                "host is an Azure managed PostgreSQL server whose name does not "
                "contain 'drill'; managed servers are treated as production unless "
                "explicitly named as a drill server"
            )
    return False, "host carries no production marker"


def declared_stores(declaration: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {entry["store"]: entry for entry in declaration.get("stores", [])}


def evaluate_guards(
    *,
    store: str,
    source: Endpoint,
    target: Endpoint,
    declaration: dict[str, Any],
) -> list[Guard]:
    """Every guard must pass before any plan is considered valid.

    Guards are evaluated in both dry-run and execute mode: a plan that targets
    production is an invalid plan, not merely an unsafe execution.
    """
    guards: list[Guard] = []

    produced, detail = _is_production_host(target.host)
    guards.append(Guard("target-host-is-not-production", not produced, detail))

    target_db = target.database.lower()
    is_prod_db = target_db in PRODUCTION_DATABASE_NAMES
    guards.append(
        Guard(
            "target-database-is-not-a-production-database",
            not is_prod_db,
            (
                f"target database '{target.database}' is a known production database"
                if is_prod_db
                else f"target database '{target.database}' is not a known production database"
            ),
        )
    )

    has_prefix = target_db.startswith(REQUIRED_TARGET_DB_PREFIX)
    guards.append(
        Guard(
            "target-database-carries-drill-prefix",
            has_prefix,
            (
                f"target database must start with '{REQUIRED_TARGET_DB_PREFIX}'; got "
                f"'{target.database}'"
                if not has_prefix
                else f"target database starts with '{REQUIRED_TARGET_DB_PREFIX}'"
            ),
        )
    )

    same = (source.host, source.port, source.database.lower()) == (
        target.host,
        target.port,
        target_db,
    )
    guards.append(
        Guard(
            "target-is-not-the-source",
            not same,
            (
                "target resolves to the same host/port/database as the source"
                if same
                else "target is a distinct endpoint from the source"
            ),
        )
    )

    stores = declared_stores(declaration)
    known = store in stores
    source_matches = known and source.database.lower() == store.lower()
    guards.append(
        Guard(
            "source-is-a-declared-critical-store",
            source_matches,
            (
                f"'{store}' is declared and the source database matches it"
                if source_matches
                else (
                    f"'{store}' is not declared in {DECLARATION_PATH.name}"
                    if not known
                    else f"source database '{source.database}' does not match store '{store}'"
                )
            ),
        )
    )

    return guards


def _rpo_rto_context(store: str, declaration: dict[str, Any]) -> dict[str, Any]:
    entry = declared_stores(declaration).get(store)
    if entry is None:
        return {
            "store": store,
            "status": "NOT_DECLARED",
            "rpoMinutes": None,
            "rtoMinutes": None,
        }
    return {
        "store": store,
        "status": entry.get("status"),
        "criticality": entry.get("criticality"),
        "rpoMinutes": entry.get("rpoMinutes"),
        "rtoMinutes": entry.get("rtoMinutes"),
        "ratifiedBy": declaration.get("ratifiedBy"),
    }


def _objective_verdict(
    context: dict[str, Any], measured_seconds: float | None
) -> dict[str, Any]:
    """Never assert MET/BREACHED against an undeclared target."""
    ratified_by = context.get("ratifiedBy")
    if (
        context.get("status") != "DECLARED"
        or context.get("rtoMinutes") is None
        or not isinstance(ratified_by, str)
        or not ratified_by.strip()
    ):
        return {
            "verdict": "UNDECLARED_CANNOT_ASSERT",
            "reason": (
                "No owner-ratified RPO/RTO exists for this store, so 'recovered "
                "within objective' is undefined."
            ),
        }
    rto_minutes = context["rtoMinutes"]
    if type(rto_minutes) is not int or rto_minutes < 0:
        return {
            "verdict": "INVALID_OBJECTIVE_CANNOT_ASSERT",
            "reason": "RTO minutes must be a non-negative integer.",
        }
    if measured_seconds is None:
        return {"verdict": "NOT_MEASURED", "reason": "drill was not executed"}
    if (
        type(measured_seconds) not in (int, float)
        or measured_seconds < 0
        or (isinstance(measured_seconds, float) and not math.isfinite(measured_seconds))
    ):
        return {
            "verdict": "INVALID_MEASUREMENT_CANNOT_ASSERT",
            "reason": "Drill recovery seconds must be a finite, non-negative number.",
        }
    budget = rto_minutes * 60
    met = measured_seconds <= budget
    return {
        "verdict": "MET" if met else "BREACHED",
        "reason": f"measured {measured_seconds}s against a {budget}s RTO budget",
    }


# --------------------------------------------------------------------------
# Execution path. Nothing below runs unless --execute is supplied AND every
# guard passed.
# --------------------------------------------------------------------------


def _connect(endpoint_dsn: str):
    try:
        import pathlib as _sqle_plib
        import sys as _sqle_sys

        for _sqle_d in [
            *_sqle_plib.Path(__file__).resolve().parents,
            _sqle_plib.Path.cwd(),
        ]:
            if (_sqle_d / "Scripts" / "_sql_env.py").exists():
                _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
                break
        from _sql_env import connect as _sql_connect  # noqa: E402
        from _sql_env import sql_cmd as _sql_cmd
        from _sql_env import sql_connection_string as _sql_connstr
        from _sql_env import sql_errors as _sql_errors
        from _sql_env import try_sql_connection_string as _sql_connstr_opt
    except ImportError:
        try:
            from _sql_env import connect as _sql_connect  # noqa: E402
            from _sql_env import sql_cmd as _sql_cmd
            from _sql_env import sql_connection_string as _sql_connstr
            from _sql_env import sql_errors as _sql_errors
            from _sql_env import try_sql_connection_string as _sql_connstr_opt
        except ImportError as exc:
            raise RuntimeError(
                "neither psycopg nor psycopg2 is installed; the drill cannot connect"
            ) from exc
    return _sql_connect(endpoint_dsn)


def _quote_ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def list_table_counts(
    dsn: str, *, read_only: bool = True
) -> list[tuple[str, str, int]]:
    """Enumerate base tables and count rows. Opens the session READ ONLY."""
    counts: list[tuple[str, str, int]] = []
    with _connect(dsn) as conn:
        with conn.cursor() as cur:
            if read_only:
                cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(
                """
                SELECT table_schema, table_name
                  FROM information_schema.tables
                 WHERE table_type = 'BASE TABLE'
                   AND table_schema NOT IN ('pg_catalog', 'information_schema')
                 ORDER BY table_schema, table_name
                """
            )
            tables = [(row[0], row[1]) for row in cur.fetchall()]
            for schema, table in tables:
                cur.execute(
                    f"SELECT count(*) FROM {_quote_ident(schema)}.{_quote_ident(table)}"
                )
                counts.append((schema, table, cur.fetchone()[0]))
    return counts


def _require_tool(name: str) -> str:
    from shutil import which

    path = which(name)
    if not path:
        raise RuntimeError(f"required tool '{name}' is not on PATH")
    return path


def reconcile(
    source_counts: Sequence[tuple[str, str, int]],
    target_counts: Sequence[tuple[str, str, int]],
) -> tuple[list[TableCount], dict[str, Any]]:
    target_map = {(schema, table): rows for schema, table, rows in target_counts}
    source_keys = {(schema, table) for schema, table, _ in source_counts}
    merged: list[TableCount] = [
        TableCount(
            schema, table, source_rows=rows, target_rows=target_map.get((schema, table))
        )
        for schema, table, rows in source_counts
    ]
    for schema, table, rows in target_counts:
        if (schema, table) not in source_keys:
            merged.append(TableCount(schema, table, source_rows=None, target_rows=rows))
    matched = [c for c in merged if c.matched]
    mismatched = [c for c in merged if not c.matched]
    summary = {
        "tablesCompared": len(merged),
        "tablesMatched": len(matched),
        "tablesMismatched": len(mismatched),
        "mismatchedTables": [c.qualified for c in mismatched],
        "verdict": "RECONCILED" if merged and not mismatched else "NOT_RECONCILED",
    }
    return merged, summary


def run_drill(
    *,
    source_dsn: str,
    target_dsn: str,
    correlation_id: str,
    jobs: int,
    runner: Callable[[list[str]], subprocess.CompletedProcess] | None = None,
) -> dict[str, Any]:
    """Dump the source, restore into the isolated target, reconcile row counts."""
    exec_runner = runner or (
        lambda args: subprocess.run(args, capture_output=True, text=True, check=False)
    )
    pg_dump = _require_tool("pg_dump")
    pg_restore = _require_tool("pg_restore")

    log("INFO", "counting source rows", correlation_id)
    source_counts = list_table_counts(source_dsn, read_only=True)
    source_observed = utcnow()

    with tempfile.TemporaryDirectory(prefix="korenet-dr-drill-") as tmp:
        dump_path = Path(tmp) / "source.dump"
        dump_started = utcnow()
        log("INFO", "starting pg_dump", correlation_id)
        result = exec_runner(
            [
                pg_dump,
                "--format=custom",
                "--no-owner",
                "--no-acl",
                "--file",
                str(dump_path),
                source_dsn,
            ]
        )
        if result.returncode != 0:
            raise RuntimeError(f"pg_dump failed with exit code {result.returncode}")
        dump_completed = utcnow()

        restore_started = utcnow()
        log("INFO", "starting pg_restore into isolated target", correlation_id)
        result = exec_runner(
            [
                pg_restore,
                "--no-owner",
                "--no-acl",
                "--exit-on-error",
                f"--jobs={jobs}",
                "--dbname",
                target_dsn,
                str(dump_path),
            ]
        )
        if result.returncode != 0:
            raise RuntimeError(f"pg_restore failed with exit code {result.returncode}")
        restore_completed = utcnow()

    log("INFO", "counting restored rows", correlation_id)
    target_counts = list_table_counts(target_dsn, read_only=True)

    merged, summary = reconcile(source_counts, target_counts)
    started = datetime.fromisoformat(dump_started.replace("Z", "+00:00"))
    finished = datetime.fromisoformat(restore_completed.replace("Z", "+00:00"))
    return {
        "restoreExercised": True,
        "sourceObservedUtc": source_observed,
        "dumpStartedUtc": dump_started,
        "dumpCompletedUtc": dump_completed,
        "restoreStartedUtc": restore_started,
        "restoreCompletedUtc": restore_completed,
        "measuredDrillRecoverySeconds": (finished - started).total_seconds(),
        "tables": [c.as_dict() for c in merged],
        "reconciliation": summary,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="restore_drill.py",
        description="KoreNet DR restore drill — dry-run by default, isolated target only.",
    )
    parser.add_argument(
        "--store", required=True, help="declared store name, e.g. korenet_fabric"
    )
    parser.add_argument(
        "--source-dsn-env",
        default="DR_SOURCE_DSN",
        help="env var holding the SOURCE connection string (read-only use)",
    )
    parser.add_argument(
        "--target-dsn-env",
        default="DR_TARGET_DSN",
        help="env var holding the ISOLATED TARGET connection string",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="perform the drill. Omitted by default: the script plans and touches nothing.",
    )
    parser.add_argument("--jobs", type=int, default=4, help="pg_restore parallel jobs")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument(
        "--evidence-out",
        default=None,
        help="write the evidence document to this path in addition to stdout",
    )
    return parser


def main(argv: Sequence[str] | None = None, env: dict[str, str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    environ = dict(os.environ if env is None else env)

    correlation_id = (
        args.correlation_id
        or environ.get("KORENET_CORRELATION_ID")
        or str(uuid.uuid4())
    )

    evidence: dict[str, Any] = {
        "eventType": EVENT_TYPE,
        "correlationId": correlation_id,
        "causationId": environ.get("KORENET_CAUSATION_ID"),
        "timestampUtc": utcnow(),
        "source": SOURCE_NAME,
        "severity": "INFO",
        "store": args.store,
        "mode": "EXECUTE" if args.execute else "DRY_RUN",
        "sourceAccess": "READ_ONLY",
        "movesMoney": False,
        "restoreExercised": False,
        "verdict": "NOT_EXERCISED",
    }

    def emit(code: int) -> int:
        text = json.dumps(evidence, indent=2, default=str)
        print(text)
        if args.evidence_out:
            path = Path(args.evidence_out)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text + "\n", encoding="utf-8")
        return code

    try:
        declaration = json.loads(DECLARATION_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        evidence.update(
            severity="ERROR", verdict="REFUSED", reason=f"declaration unreadable: {exc}"
        )
        return emit(2)

    try:
        source = parse_dsn(environ.get(args.source_dsn_env))
        target = parse_dsn(environ.get(args.target_dsn_env))
    except DrillConfigError as exc:
        evidence.update(severity="ERROR", verdict="REFUSED", reason=str(exc))
        log("ERROR", str(exc), correlation_id)
        return emit(2)

    evidence["sourceEndpoint"] = source.label
    evidence["targetEndpoint"] = target.label

    guards = evaluate_guards(
        store=args.store, source=source, target=target, declaration=declaration
    )
    evidence["guards"] = [g.as_dict() for g in guards]
    refusals = [g for g in guards if not g.passed]

    objective = _rpo_rto_context(args.store, declaration)
    evidence["declaredObjectives"] = objective

    if refusals:
        evidence.update(
            severity="CRITICAL",
            verdict="REFUSED",
            reason="; ".join(g.detail for g in refusals),
        )
        log(
            "CRITICAL",
            "restore drill refused: target failed a safety guard",
            correlation_id,
            refusedGuards=[g.name for g in refusals],
        )
        return emit(3)

    evidence["plan"] = {
        "dump": f"pg_dump --format=custom --no-owner --no-acl <source:{source.label}>",
        "restore": f"pg_restore --no-owner --no-acl --exit-on-error --jobs={args.jobs} "
        f"--dbname <target:{target.label}>",
        "reconcile": "per-table count(*) on source and target, compared exactly",
    }
    evidence["limitations"] = [
        "A logical dump/restore drill measures recovery of data content, not the "
        "production recovery path. Production recovery for an Azure managed server "
        "uses point-in-time or geo restore, which has different timing characteristics.",
        "RPO is not measured by this drill. The dump is taken at drill time, so "
        "data loss is zero by construction; real RPO depends on the managed backup "
        "configuration and must be evidenced separately.",
        "Region-loss failover is not exercised by this drill.",
    ]

    if not args.execute:
        evidence.update(
            verdict="NOT_EXERCISED",
            reason="dry-run: --execute was not supplied, so nothing was dumped, "
            "restored or written. This is a plan, not evidence of recovery.",
            objectiveVerdict=_objective_verdict(objective, None),
        )
        log("INFO", "restore drill planned (dry-run)", correlation_id, store=args.store)
        return emit(0)

    try:
        result = run_drill(
            source_dsn=environ[args.source_dsn_env],
            target_dsn=environ[args.target_dsn_env],
            correlation_id=correlation_id,
            jobs=args.jobs,
        )
    except RuntimeError as exc:
        evidence.update(severity="ERROR", verdict="FAILED", reason=str(exc))
        log("ERROR", f"restore drill could not run: {exc}", correlation_id)
        return emit(5)

    evidence.update(result)
    reconciled = result["reconciliation"]["verdict"] == "RECONCILED"
    evidence["verdict"] = "PASS" if reconciled else "FAIL"
    evidence["severity"] = "INFO" if reconciled else "HIGH"
    evidence["objectiveVerdict"] = _objective_verdict(
        objective, result["measuredDrillRecoverySeconds"]
    )
    log(
        "INFO" if reconciled else "HIGH",
        f"restore drill completed with verdict {evidence['verdict']}",
        correlation_id,
        store=args.store,
    )
    return emit(0 if reconciled else 4)


if __name__ == "__main__":
    sys.exit(main())

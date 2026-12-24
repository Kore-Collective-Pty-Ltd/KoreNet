#!/usr/bin/env python3
"""KoreNet inbound bank-application monitor (read-only).

Runs on a schedule (CronJob). Counts pending inbound onboarding applications
across every onboarding pipeline and emits a single structured JSON line that
Container Insights / Log Analytics ingests. An alert rule fires when
`event == "NEW_INBOUND_APPLICATIONS"` and `pendingTotal > 0`.

Doctrine:
  * Read-only. No writes, no DDL/DML — only SELECT.
  * Never prints the connection string or any secret value.
  * Structured JSON logs with correlationId, severity, timestamp, source.
  * On failure emits a CRITICAL JSON line to stderr and exits non-zero so a
    Log Analytics alert on `severity == "CRITICAL"` can route to
    korenet-infrastructure-errors.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime, timezone

SOURCE = "bank-application-monitor"

# status values that are NOT an active inbound request awaiting our action
TERMINAL = ("draft", "rejected", "activated", "withdrawn", "declined")

# Submitters that are internal sovereign-stack machinery (backfill / activation /
# self-onboarding / test) rather than genuine external institutions. Records from
# these are NOT counted as inbound requests. Any submitter email without an "@"
# (a process name) and any "@korenet.cloud" address are also treated as internal.
INTERNAL_SUBMITTERS = {
    "sovereign_stack_override_backfill",
    "api_access_credentials_application",
    "sovereign_global_activations",
    "sovereign-stack@korenet.cloud",
    "retry-test",
}
INTERNAL_EMAIL_DOMAIN = "@korenet.cloud"

# inbound onboarding pipelines; status and name columns are resolved at runtime
# from information_schema because casing differs between tables.
PIPELINE_TABLES = [
    "bank_applications",
    "country_applications",
    "entity_applications",
    "kingdom_applications",
    "nation_applications",
    "partner_applications",
    "asset_applications",
]


def _log(severity: str, event: str, correlation_id: str, **fields) -> None:
    rec = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "source": SOURCE,
        "event": event,
        "correlationId": correlation_id,
    }
    rec.update(fields)
    stream = sys.stderr if severity in ("CRITICAL", "HIGH") else sys.stdout
    print(json.dumps(rec, default=str), file=stream, flush=True)


def _notify_teams(correlation_id: str, pending_total: int,
                  by_pipeline: dict, institutions: list) -> None:
    """Best-effort Teams post via the MSTeamsNotification module.

    Never raises: a Teams outage must not fail the monitor. The structured log,
    Log Analytics alert, and email action group remain the primary signals.
    """
    url = os.environ.get("MSTEAMS_NOTIFY_URL", "").strip()
    channel_id = os.environ.get("TEAMS_CHANNEL_ID", "").strip()
    team_id = os.environ.get("TEAMS_TEAM_ID", "").strip()
    if not url or not channel_id:
        return
    names = ", ".join(institutions[:10]) if institutions else "(see pipeline breakdown)"
    text = (
        f"\U0001F3E6 **New inbound onboarding application(s) detected** "
        f"({pending_total} pending)\n\n"
        f"By pipeline: {json.dumps(by_pipeline)}\n"
        f"Institutions: {names}\n"
        f"correlationId: {correlation_id}"
    )
    payload = {"channelId": channel_id, "teamId": team_id, "text": text}
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        resp = urllib.request.urlopen(req, timeout=10)
        _log("INFO", "TEAMS_NOTIFY_OK", correlation_id, status=resp.getcode())
    except Exception as e:  # noqa: BLE001 - best-effort, never fatal
        _log("MEDIUM", "TEAMS_NOTIFY_FAILED", correlation_id,
             message=str(e)[:200])


def _q(name: str) -> str:
    """Quote a T-SQL identifier."""
    return "[" + name.replace("]", "]]") + "]"


def _parse_conn(cs: str) -> str:
    """Normalise an ADO.NET-style connection string into an ODBC one for
    pyodbc. Ensures a DRIVER= is present and maps User Id/Password-style
    keys to UID/PWD."""
    pairs = {}
    for part in cs.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            pairs[k.strip().lower()] = v.strip()
    if "driver" not in pairs:
        pairs["driver"] = "{ODBC Driver 18 for SQL Server}"
    server = pairs.pop("host", None) or pairs.get("server")
    if server:
        if "port" in pairs and "," not in server and "tcp:" not in server:
            server = f"{server},{pairs.pop('port')}"
        pairs["server"] = server
    pairs.pop("port", None)
    for src, dst in (("user id", "uid"), ("username", "uid"), ("user", "uid"),
                     ("password", "pwd")):
        if src in pairs and dst not in pairs:
            pairs[dst] = pairs.pop(src)
    auth = pairs.get("authentication", "")
    if auth.lower().replace(" ", "") == "activedirectoryserviceprincipal":
        pairs["authentication"] = "ActiveDirectoryServicePrincipal"
    elif auth.lower().replace(" ", "") == "activedirectorydefault":
        # ODBC has no DefaultAzureCredential chain — use the SP creds if present.
        pairs["authentication"] = "ActiveDirectoryServicePrincipal"
    for key in ("encrypt", "trustservercertificate"):
        v = pairs.get(key, "").lower()
        if v in ("true", "mandatory", "strict"):
            pairs[key] = "yes"
        elif v in ("false", "optional"):
            pairs[key] = "no"
    pairs.setdefault("encrypt", "yes")
    pairs.setdefault("trustservercertificate", "no")
    pairs.setdefault("applicationintent", "ReadOnly")
    pairs.setdefault("connection timeout", "20")
    return ";".join(f"{k}={v}" for k, v in pairs.items())


def main() -> int:
    correlation_id = os.environ.get("CORRELATION_ID") or str(uuid.uuid4())

    cs = ""
    for k in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__DefaultConnection",
        "FABRIC_DB_CONNECTION_STRING",
        "DATABASE_CONNECTION_STRING",
        "DB_CONNECTION_STRING",
    ):
        v = os.environ.get(k, "").strip()
        if v:
            cs = v
            break
    if not cs:
        _log("CRITICAL", "MONITOR_MISCONFIGURED", correlation_id,
             message="no KORENET_SQL_CONNECTION_STRING/SQL_CONNECTION_STRING in env")
        return 2

    odbc_cs = _parse_conn(cs)

    try:
        import pyodbc  # provided by the monitor image
    except Exception as e:  # pragma: no cover
        _log("CRITICAL", "MONITOR_DRIVER_MISSING", correlation_id,
             message=f"pyodbc import failed: {e}")
        return 3

    try:
        conn = pyodbc.connect(odbc_cs, timeout=20, autocommit=True)
    except Exception as e:
        _log("CRITICAL", "MONITOR_DB_UNREACHABLE", correlation_id,
             message=f"connect failed: {str(e)[:200]}")
        return 4

    pending_total = 0
    by_pipeline: dict[str, int] = {}
    bank_institutions: list[str] = []

    try:
        cur = conn.cursor()
        placeholders = ",".join(["?"] * len(TERMINAL))
        internal_ph = ",".join(["?"] * len(INTERNAL_SUBMITTERS))
        internal_list = tuple(sorted(INTERNAL_SUBMITTERS))
        for table in PIPELINE_TABLES:
            cur.execute(
                "SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_NAME = ? AND TABLE_TYPE = 'BASE TABLE'",
                (table,),
            )
            row = cur.fetchone()
            if row is None:
                continue
            schema = row[0]
            # Resolve actual column names (casing differs between tables).
            cur.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
                (schema, table),
            )
            cols = [r[0] for r in cur.fetchall()]
            status_col = next((c for c in cols if c.lower() == "status"), None)
            if not status_col:
                continue
            name_col = next(
                (c for c in cols if c.lower() in (
                    "institutionname", "institution_name", "entityname",
                    "entity_name", "countryname", "country_name",
                    "partnername", "partner_name", "name")),
                None,
            )
            created_col = next(
                (c for c in cols if c.lower() in ("createdat", "created_at")),
                None,
            )
            email_col = next(
                (c for c in cols if c.lower() in (
                    "submittedbyemail", "submitted_by_email")),
                None,
            )

            qtable = f"{_q(schema)}.{_q(table)}"

            # Build the "genuine external inbound" predicate.
            where = [f'lower({_q(status_col)}) NOT IN ({placeholders})']
            args: list = list(TERMINAL)
            if email_col:
                where.append(f'{_q(email_col)} LIKE ?')
                args.append("%@%")  # must look like an email
                where.append(f'lower({_q(email_col)}) NOT LIKE ?')
                args.append(f"%{INTERNAL_EMAIL_DOMAIN}")
                where.append(f'lower({_q(email_col)}) NOT IN ({internal_ph})')
                args.extend(internal_list)
            where_sql = " AND ".join(where)

            cur.execute(f'SELECT COUNT(*) FROM {qtable} WHERE {where_sql}', args)
            n = cur.fetchone()[0]
            if n:
                by_pipeline[table] = n
                pending_total += n
                if name_col and table == "bank_applications":
                    # T-SQL has no NULLS LAST — emulate with a CASE key.
                    order = (
                        f'ORDER BY CASE WHEN {_q(created_col)} IS NULL '
                        f'THEN 1 ELSE 0 END, {_q(created_col)} DESC'
                        if created_col else ""
                    )
                    cur.execute(
                        f'SELECT TOP 25 {_q(name_col)} FROM {qtable} WHERE {where_sql} '
                        f'{order}',
                        args,
                    )
                    bank_institutions = [r[0] for r in cur.fetchall()]
        conn.close()
    except Exception as e:
        _log("CRITICAL", "MONITOR_QUERY_FAILED", correlation_id,
             message=f"query failed: {str(e)[:200]}")
        return 5

    if pending_total > 0:
        _log("HIGH", "NEW_INBOUND_APPLICATIONS", correlation_id,
             pendingTotal=pending_total, byPipeline=by_pipeline,
             bankInstitutions=bank_institutions)
        _notify_teams(correlation_id, pending_total, by_pipeline, bank_institutions)
    else:
        _log("INFO", "NO_INBOUND_APPLICATIONS", correlation_id,
             pendingTotal=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())

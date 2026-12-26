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
import struct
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
# from INFORMATION_SCHEMA because casing differs between tables.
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


def _notify_teams(
    correlation_id: str, pending_total: int, by_pipeline: dict, institutions: list
) -> None:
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
        f"\U0001f3e6 **New inbound onboarding application(s) detected** "
        f"({pending_total} pending)\n\n"
        f"By pipeline: {json.dumps(by_pipeline)}\n"
        f"Institutions: {names}\n"
        f"correlationId: {correlation_id}"
    )
    payload = {"channelId": channel_id, "teamId": team_id, "text": text}
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        _log("INFO", "TEAMS_NOTIFY_OK", correlation_id, status=resp.getcode())
    except Exception as e:  # noqa: BLE001 - best-effort, never fatal
        _log("MEDIUM", "TEAMS_NOTIFY_FAILED", correlation_id, message=str(e)[:200])


# Azure SQL schema holding the onboarding pipelines (PG `public` -> `fabric`).
SQL_SCHEMA = "fabric"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"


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
    return pairs


def _pick_driver(pyodbc) -> str:
    installed = [
        d
        for d in pyodbc.drivers()
        if d.startswith("ODBC Driver ") and d.endswith(" for SQL Server")
    ]
    if not installed:
        raise RuntimeError("no 'ODBC Driver NN for SQL Server' installed")
    return sorted(installed, key=lambda d: int(d.split()[2]), reverse=True)[0]


def _odbc_connection(cs: str, pyodbc) -> tuple[str, dict | None]:
    """Translate an ADO-style Azure SQL connection string into an ODBC string.

    SQL auth (User Id/Password) and ODBC-native Authentication modes pass
    through; otherwise an Entra token (workload identity via azure-identity,
    or KORENET_SQL_ACCESS_TOKEN) is attached. Secret values are never logged.
    """
    p = _parse_conn(cs)
    if "driver" in p:
        odbc = (
            cs
            if "applicationintent" in p
            else cs.rstrip(";") + ";ApplicationIntent=ReadOnly"
        )
        return odbc, None
    server = (p.get("server") or p.get("data source") or p.get("address") or "").strip()
    if server.lower().startswith("tcp:"):
        server = server[4:]
    database = p.get("database") or p.get("initial catalog")
    if not server or not database:
        raise RuntimeError("SQL connection string is missing Server/Database")
    user = p.get("user id") or p.get("uid") or p.get("username")
    password = p.get("password") or p.get("pwd")
    auth = (p.get("authentication") or "").replace(" ", "")
    if auth.lower() == "activedirectorymanagedidentity":
        auth = "ActiveDirectoryMsi"  # ODBC Driver 18 keyword
    parts = [
        f"DRIVER={{{_pick_driver(pyodbc)}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        "Encrypt=yes",
        "TrustServerCertificate=no",
        "ApplicationIntent=ReadOnly",
    ]
    attrs = None
    if auth and auth.lower() not in (
        "activedirectorydefault",
        "activedirectoryworkloadidentity",
    ):
        parts.append(f"Authentication={auth}")
        if user:
            parts.append(f"UID={user}")
        if password:
            parts.append(f"PWD={password}")
    elif user and password and not auth:
        parts.append(f"UID={user}")
        parts.append(f"PWD={password}")
    else:
        token = os.environ.get("KORENET_SQL_ACCESS_TOKEN", "").strip()
        if not token:
            from azure.identity import DefaultAzureCredential  # ncd-portal image

            token = (
                DefaultAzureCredential(exclude_interactive_browser_credential=True)
                .get_token(_SQL_TOKEN_SCOPE)
                .token
            )
        raw = token.encode("utf-16-le")
        attrs = {
            _SQL_COPT_SS_ACCESS_TOKEN: struct.pack(f"<I{len(raw)}s", len(raw), raw)
        }
    return ";".join(parts), attrs


def _q(identifier: str) -> str:
    """Bracket-quote a T-SQL identifier (names come from INFORMATION_SCHEMA)."""
    return "[" + identifier.replace("]", "]]") + "]"


def main() -> int:
    correlation_id = os.environ.get("CORRELATION_ID") or str(uuid.uuid4())

    cs = ""
    for k in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricSqlDb",
    ):
        v = os.environ.get(k, "").strip()
        if v:
            cs = v
            break
    if not cs:
        _log(
            "CRITICAL",
            "MONITOR_MISCONFIGURED",
            correlation_id,
            message="no KORENET_SQL_CONNECTION_STRING in env",
        )
        return 2

    try:
        import pyodbc  # provided by the ncd-portal base image (msodbcsql18)
    except Exception as e:  # pragma: no cover
        _log(
            "CRITICAL",
            "MONITOR_DRIVER_MISSING",
            correlation_id,
            message=f"pyodbc import failed: {e}",
        )
        return 3

    try:
        odbc, attrs = _odbc_connection(cs, pyodbc)
        if attrs:
            conn = pyodbc.connect(odbc, timeout=20, autocommit=True, attrs_before=attrs)
        else:
            conn = pyodbc.connect(odbc, timeout=20, autocommit=True)
    except Exception as e:
        _log(
            "CRITICAL",
            "MONITOR_DB_UNREACHABLE",
            correlation_id,
            message=f"connect failed: {str(e)[:200]}",
        )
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
            cur.execute("SELECT OBJECT_ID(?, 'U')", (f"{SQL_SCHEMA}.{table}",))
            if cur.fetchone()[0] is None:
                continue
            schema = SQL_SCHEMA
            # Resolve actual column names (casing differs between tables).
            cur.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA=? AND TABLE_NAME=?",
                (SQL_SCHEMA, table),
            )
            cols = [r[0] for r in cur.fetchall()]
            status_col = next((c for c in cols if c.lower() == "status"), None)
            if not status_col:
                continue
            name_col = next(
                (
                    c
                    for c in cols
                    if c.lower()
                    in (
                        "institutionname",
                        "institution_name",
                        "entityname",
                        "entity_name",
                        "countryname",
                        "country_name",
                        "partnername",
                        "partner_name",
                        "name",
                    )
                ),
                None,
            )
            created_col = next(
                (c for c in cols if c.lower() in ("createdat", "created_at")),
                None,
            )
            email_col = next(
                (
                    c
                    for c in cols
                    if c.lower() in ("submittedbyemail", "submitted_by_email")
                ),
                None,
            )

            qtable = f"{_q(schema)}.{_q(table)}"

            # Build the "genuine external inbound" predicate.
            where = [f"LOWER({_q(status_col)}) NOT IN ({placeholders})"]
            args: list = list(TERMINAL)
            if email_col:
                where.append(f"{_q(email_col)} LIKE ?")
                args.append("%@%")  # must look like an email
                where.append(f"LOWER({_q(email_col)}) NOT LIKE ?")
                args.append(f"%{INTERNAL_EMAIL_DOMAIN}")
                where.append(f"LOWER({_q(email_col)}) NOT IN ({internal_ph})")
                args.extend(internal_list)
            where_sql = " AND ".join(where)
            source = f"{_q(SQL_SCHEMA)}.{_q(table)}"

            cur.execute(f"SELECT COUNT(*) FROM {source} WHERE {where_sql}", args)
            n = cur.fetchone()[0]
            if n:
                by_pipeline[table] = n
                pending_total += n
                if name_col and table == "bank_applications":
                    order = (
                        (
                            f"ORDER BY CASE WHEN {_q(created_col)} IS NULL THEN 1 ELSE 0 END, "
                            f"{_q(created_col)} DESC"
                        )
                        if created_col
                        else ""
                    )
                    cur.execute(
                        f"SELECT TOP (25) {_q(name_col)} FROM {source} WHERE {where_sql} "
                        f"{order}",
                        args,
                    )
                    bank_institutions = [r[0] for r in cur.fetchall()]
        conn.close()
    except Exception as e:
        _log(
            "CRITICAL",
            "MONITOR_QUERY_FAILED",
            correlation_id,
            message=f"query failed: {str(e)[:200]}",
        )
        return 5

    if pending_total > 0:
        _log(
            "HIGH",
            "NEW_INBOUND_APPLICATIONS",
            correlation_id,
            pendingTotal=pending_total,
            byPipeline=by_pipeline,
            bankInstitutions=bank_institutions,
        )
        _notify_teams(correlation_id, pending_total, by_pipeline, bank_institutions)
    else:
        _log("INFO", "NO_INBOUND_APPLICATIONS", correlation_id, pendingTotal=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())

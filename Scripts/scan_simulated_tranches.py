#!/usr/bin/env python3
"""W6-TRANCHE-SCAN — read-only audit scan for SIMULATED / PLACEHOLDER payment
tranches in the production Azure SQL (KoreNetProd) database. PostgreSQL is
retired.

Background
----------
Prior audit waves (W3-FORCE-GAP §8, W5-RECONCILER) established that
``KorePaymentMirrorChainClient`` persisted fabricated / placeholder chain
tx-hashes (``0x`` + sha256 fallback pre-fix; ``SIMULATED-PLACEHOLDER-<sha256>``
post-fix, gated to off-prod test mode) into ``korenet_fabric`` tranche stores.
W5 scanned ONLY the four ``tx_hash_*`` columns of
``dbo.payment_mirror_tranches``. This scanner is the broader W6 pass:
it discovers payment/tranche-shaped tables across the fabric schemas and
scans ALL text columns for SIMULATED / PLACEHOLDER / TEST-only / fake-hash
markers, then cross-checks whether flagged rows were later promoted to
settled / credited / confirmed states.

READ-ONLY GUARANTEE
-------------------
- Every statement goes through a cursor guard that refuses anything other
  than SELECT, and a per-statement query timeout is set. The script issues
  SELECT / INFORMATION_SCHEMA queries ONLY. There is intentionally no
  ``--apply`` mode — this is an audit tool.
- It never prints the connection string or any credential; it is used only
  to connect.

Connection-string resolution order (first non-empty wins):
  1. ``--dsn`` argument
  2. ``--dsn-file PATH`` argument
  3. ``KORENET_SQL_CONNECTION_STRING`` / ``SQL_CONNECTION_STRING`` /
     ``ConnectionStrings__SqlConnection`` / ``ConnectionStrings__FabricSqlDb`` /
     ``ConnectionStrings__KoreNetDb`` env
  4. ``KORENET_SQL_CONNECTION_STRING_FILE`` env → file containing it

Outputs
-------
- JSON report (default stdout, or ``--json-out PATH``)
- Human-readable summary to stdout (or ``--md-out PATH``)

Usage
-----
    python Scripts/scan_simulated_tranches.py                      # discover + scan
    python Scripts/scan_simulated_tranches.py --schemas dbo,fabric
    python Scripts/scan_simulated_tranches.py --tables dbo.payment_mirror_tranches
    KORENET_SQL_CONNECTION_STRING="Server=...;Database=KoreNetProd;..." \\
        python Scripts/scan_simulated_tranches.py --json-out scan.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# --------------------------------------------------------------------------- #
# Marker definitions                                                           #
# --------------------------------------------------------------------------- #
# Text markers that indicate simulated / placeholder / test-only provenance.
# Applied case-insensitively against every text column of candidate tables.
MARKER_RES: List[Tuple[str, re.Pattern]] = [
    ("simulated_placeholder_prefix", re.compile(r"SIMULATED-PLACEHOLDER-", re.I)),
    ("simulated_word", re.compile(r"simulat", re.I)),
    ("placeholder_word", re.compile(r"placeholder", re.I)),
    ("test_only", re.compile(r"test[-_ ]?only|testmode|test_mode", re.I)),
    (
        "fake_hash",
        re.compile(r"fake[-_ ]?(tx[-_ ]?)?hash|notreal|not_real|dummy[-_ ]?hash", re.I),
    ),
    ("fabricated", re.compile(r"\bfabricated\b", re.I)),
]

# Status values that mean the record reached an authoritative end-state —
# i.e. a placeholder-marked row that was PROMOTED is the worst case.
PROMOTED_STATUS_RE = re.compile(
    r"^(settled|credited|confirmed|completed|redeemed|posted|final|"
    r"finalized|paid|disbursed|executed|success|succeeded|closed)$",
    re.I,
)
ACTIVE_STATUS_RE = re.compile(r"^(active|pending|open|initiated|minted|new)$", re.I)

# Tables whose names suggest payment / tranche / settlement records.
TABLE_NAME_RE = re.compile(
    r"tranche|payment|settle|transaction|mirror|payout|disbursement|"
    r"instruction|credit|remittance|ledger_entry",
    re.I,
)
# Schemas worth scanning in the KoreNetProd DB (plus 'dbo').
DEFAULT_SCHEMAS = (
    "dbo",
    "fabric",
    "payments_sa",
    "settlement",
    "finality",
    "kore_control",
    "genesis_remediation",
    "persistence",
    "payments",
    "escrow",
    "mlg_anomaly_hunt",
)
MAX_ROWS_PER_TABLE = 5000
STATEMENT_TIMEOUT_MS = 30000


# --------------------------------------------------------------------------- #
# Connection handling (Azure SQL via Scripts/_sql_env.py)                      #
# --------------------------------------------------------------------------- #
DSN_ENV_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
)
DSN_FILE_ENV = "KORENET_SQL_CONNECTION_STRING_FILE"


def resolve_dsn(args: argparse.Namespace) -> Tuple[Optional[str], Optional[str]]:
    """Return (connection string, source_description). Never echoes the value."""
    if getattr(args, "dsn", None):
        return args.dsn.strip(), "--dsn argument"
    if getattr(args, "dsn_file", None):
        p = Path(args.dsn_file)
        if p.is_file():
            return p.read_text(encoding="utf-8").strip(), f"--dsn-file {p}"
        return None, f"--dsn-file {p} does not exist"
    for var in DSN_ENV_VARS:
        v = os.environ.get(var)
        if v:
            return v.strip(), f"env {var}"
    dsn_file_env = os.environ.get(DSN_FILE_ENV)
    if dsn_file_env and Path(dsn_file_env).is_file():
        return (
            Path(dsn_file_env).read_text(encoding="utf-8").strip(),
            f"env {DSN_FILE_ENV} ({dsn_file_env})",
        )
    return None, None


class ReadOnlyViolation(RuntimeError):
    """Raised when anything other than a SELECT is attempted."""


_SELECT_ONLY_RE = re.compile(r"^\s*SELECT\b", re.I)


class _ReadOnlyCursor:
    """Cursor guard: SQL Server has no session read-only switch, so every
    statement is checked to be a SELECT before it reaches the driver."""

    def __init__(self, cur):
        self._cur = cur

    def execute(self, sql, params=None):
        if not _SELECT_ONLY_RE.match(sql) or ";" in sql.strip().rstrip(";"):
            raise ReadOnlyViolation("scan_simulated_tranches is SELECT-only")
        return self._cur.execute(sql, params)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def close(self):
        return self._cur.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._cur.close()
        return False


class _ReadOnlyConnection:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _ReadOnlyCursor(self._conn.cursor())

    def close(self):
        return self._conn.close()


def connect(dsn: str):
    """Open a SELECT-only guarded connection. Raises on failure."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _sql_env import connect as sql_connect  # noqa: E402

    conn = sql_connect(dsn, autocommit=True, timeout=10)
    conn.set_session(readonly=True, autocommit=True)
    raw = getattr(conn, "_conn", conn)
    try:
        raw.timeout = STATEMENT_TIMEOUT_MS // 1000  # pyodbc per-statement timeout (s)
    except AttributeError:  # pragma: no cover - non-pyodbc test doubles
        pass
    return _ReadOnlyConnection(conn)


def _q(name: str) -> str:
    """Bracket-quote a SQL Server identifier."""
    return "[" + name.replace("]", "]]") + "]"


# --------------------------------------------------------------------------- #
# Schema discovery + scanning                                                    #
# --------------------------------------------------------------------------- #
@dataclass
class ColumnInfo:
    table_schema: str
    table_name: str
    column_name: str
    data_type: str


@dataclass
class RowHit:
    schema: str
    table: str
    pk_hint: str
    markers: List[str] = field(default_factory=list)
    matched_columns: Dict[str, str] = field(default_factory=dict)
    status_value: Optional[str] = None
    status_column: Optional[str] = None
    promoted: bool = False
    sample: Dict[str, Any] = field(default_factory=dict)


def is_textual(data_type: str) -> bool:
    dt = data_type.lower()
    return dt in (
        "nvarchar",
        "varchar",
        "nchar",
        "char",
        "text",
        "ntext",
        "xml",
        "sysname",
    )


def discover_tables(
    cur, schemas: List[str], table_filter: Optional[List[str]]
) -> List[Tuple[str, str]]:
    """Return [(schema, table)] for candidate payment/tranche tables."""
    if table_filter:
        out = []
        for spec in table_filter:
            if "." in spec:
                s, t = spec.split(".", 1)
            else:
                s, t = "dbo", spec
            out.append((s, t))
        return out
    if not schemas:
        return []
    placeholders = ", ".join("?" for _ in schemas)
    cur.execute(
        f"""
        SELECT TABLE_SCHEMA, TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
          AND TABLE_SCHEMA IN ({placeholders})
        ORDER BY TABLE_SCHEMA, TABLE_NAME
        """,
        tuple(schemas),
    )
    return [(r[0], r[1]) for r in cur.fetchall() if TABLE_NAME_RE.search(r[1])]


def text_columns(cur, schema: str, table: str) -> List[ColumnInfo]:
    cur.execute(
        """
        SELECT COLUMN_NAME, DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """,
        (schema, table),
    )
    return [
        ColumnInfo(schema, table, r[0], r[1])
        for r in cur.fetchall()
        if is_textual(r[1])
    ]


def pick_pk(cur, schema: str, table: str) -> Optional[str]:
    cur.execute(
        """
        SELECT TOP (1) kcu.COLUMN_NAME
        FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
        JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
          ON tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
         AND tc.TABLE_SCHEMA = kcu.TABLE_SCHEMA
         AND tc.TABLE_NAME = kcu.TABLE_NAME
        WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
          AND tc.TABLE_SCHEMA = ? AND tc.TABLE_NAME = ?
        ORDER BY kcu.ORDINAL_POSITION
        """,
        (schema, table),
    )
    row = cur.fetchone()
    return row[0] if row else None


def pick_status_column(cols: List[ColumnInfo]) -> Optional[str]:
    """Heuristic: a column literally named 'status'/'state'/'payment_status'."""
    for c in cols:
        if c.column_name.lower() in (
            "status",
            "state",
            "payment_status",
            "settlement_status",
            "tranche_status",
        ):
            return c.column_name
    return None


def scan_table(cur, schema: str, table: str, limit: int) -> Tuple[List[RowHit], str]:
    """Scan one table's text columns for markers. Returns (hits, note)."""
    cols = text_columns(cur, schema, table)
    if not cols:
        return [], "no textual columns"
    pk = pick_pk(cur, schema, table)
    status_col = pick_status_column(cols)

    col_names = [c.column_name for c in cols]
    # Build a WHERE that ORs case-insensitive LIKE checks per marker class
    # across text cols. Cheap prefilter in SQL; precise classification done
    # per-row in Python.
    where_parts = []
    params: List[Any] = []
    for _name, rx in MARKER_RES:
        # Translate regex class to a coarse LIKE prefilter per column.
        for col in col_names:
            where_parts.append(
                f"CAST({_q(col)} AS NVARCHAR(MAX)) COLLATE Latin1_General_100_CI_AS LIKE ?"
            )
            params.append("%" + _coarse_like(rx.pattern) + "%")
    if not where_parts:
        return [], "no marker predicates"

    select_cols = ", ".join(_q(c) for c in col_names)
    if pk and pk not in col_names:
        # include pk even if non-textual
        cur.execute(
            "SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? AND COLUMN_NAME=?",
            (schema, table, pk),
        )
        r = cur.fetchone()
        if r and is_textual(r[0]):
            pass
        select_cols = f"{_q(pk)}, {select_cols}"
        col_names = [pk] + col_names

    sql = (
        f"SELECT TOP (?) {select_cols} FROM {_q(schema)}.{_q(table)} "
        f'WHERE {" OR ".join(where_parts)}'
    )
    try:
        cur.execute(sql, [limit] + params)
    except Exception as exc:  # noqa: BLE001 — table may be huge/locked; note & move on
        return [], f"query failed: {exc}"
    rows = cur.fetchall()

    hits: List[RowHit] = []
    for row in rows:
        rec = dict(zip(col_names, row))
        markers = set()
        matched: Dict[str, str] = {}
        for cname, val in rec.items():
            if val is None:
                continue
            s = str(val)
            for mname, rx in MARKER_RES:
                if rx.search(s):
                    markers.add(mname)
                    matched.setdefault(cname, s[:160])
        if not markers:
            continue  # coarse LIKE false positive
        status_val = (
            str(rec.get(status_col))
            if status_col and rec.get(status_col) is not None
            else None
        )
        promoted = bool(status_val and PROMOTED_STATUS_RE.match(status_val.strip()))
        pk_hint = str(rec.get(pk))[:80] if pk else "?"
        sample = {
            k: (str(v)[:120] if v is not None else None)
            for k, v in rec.items()
            if k in matched or k == status_col or k == pk
        }
        hits.append(
            RowHit(
                schema=schema,
                table=table,
                pk_hint=pk_hint,
                markers=sorted(markers),
                matched_columns=matched,
                status_value=status_val,
                status_column=status_col,
                promoted=promoted,
                sample=sample,
            )
        )
    return hits, f"{len(rows)} candidate rows"


def _coarse_like(regex_src: str) -> str:
    """Best-effort LIKE needle from a marker regex (for SQL prefilter)."""
    # Take the most literal substring available.
    for needle in (
        "SIMULATED-PLACEHOLDER-",
        "simulat",
        "placeholder",
        "test-only",
        "test_only",
        "fake",
        "fabricated",
        "dummy",
    ):
        if needle.lower() in regex_src.lower():
            return needle
    return "simulated"


# --------------------------------------------------------------------------- #
# Reporting                                                                    #
# --------------------------------------------------------------------------- #
def build_report(
    dsn_source: str,
    schemas: List[str],
    table_notes: Dict[str, str],
    hits: List[RowHit],
    errors: List[str],
    started: str,
) -> Dict[str, Any]:
    promoted = [h for h in hits if h.promoted]
    by_table: Dict[str, int] = {}
    for h in hits:
        by_table[f"{h.schema}.{h.table}"] = by_table.get(f"{h.schema}.{h.table}", 0) + 1
    return {
        "tool": "scan_simulated_tranches.py (W6-TRANCHE-SCAN)",
        "read_only": True,
        "dsn_source": dsn_source,
        "schemas_scanned": schemas,
        "tables": table_notes,
        "summary": {
            "tables_with_marker_rows": len(by_table),
            "total_flagged_rows": len(hits),
            "promoted_rows": len(promoted),
            "hits_by_table": by_table,
        },
        "errors": errors,
        "hits": [asdict(h) for h in hits],
        "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
    }


def render_markdown(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        "# W6-TRANCHE-SCAN — Simulated/Placeholder Tranche Scan",
        "",
        f"- DSN source: `{rep['dsn_source']}` (value never printed)",
        f"- Schemas scanned: {', '.join(rep['schemas_scanned'])}",
        f"- Tables examined: {len(rep['tables'])}",
        f"- **Flagged rows: {s['total_flagged_rows']}** across "
        f"{s['tables_with_marker_rows']} table(s)",
        f"- **PROMOTED rows (marker + settled/credited status): "
        f"{s['promoted_rows']}**",
        "",
    ]
    if s["hits_by_table"]:
        lines.append("| Table | Flagged rows |")
        lines.append("|---|---|")
        for t, n in sorted(s["hits_by_table"].items()):
            lines.append(f"| `{t}` | {n} |")
        lines.append("")
    if rep["errors"]:
        lines.append("## Errors")
        for e in rep["errors"]:
            lines.append(f"- {e}")
        lines.append("")
    promoted_hits = [h for h in rep["hits"] if h.get("promoted")]
    if promoted_hits:
        lines.append("## Promoted flagged rows (IDs only)")
        for h in promoted_hits[:200]:
            lines.append(
                f"- `{h['schema']}.{h['table']}` pk={h['pk_hint']} "
                f"status={h.get('status_value')} markers={','.join(h['markers'])}"
            )
        lines.append("")
    lines.append(
        "Full row detail (truncated samples) is in the JSON report — "
        "no full row dumps are printed here."
    )
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Main                                                                         #
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--dsn",
        help="Azure SQL connection string (ADO/ODBC). "
        "Prefer env var; value is never printed.",
    )
    ap.add_argument(
        "--dsn-file", help="Path to a file containing the connection string"
    )
    ap.add_argument(
        "--schemas",
        default=",".join(DEFAULT_SCHEMAS),
        help="Comma-separated schemas to scan",
    )
    ap.add_argument(
        "--tables",
        default=None,
        help="Comma-separated schema.table list to scan " "(bypasses discovery)",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=MAX_ROWS_PER_TABLE,
        help="Max candidate rows per table",
    )
    ap.add_argument("--json-out", help="Write JSON report to this path")
    ap.add_argument("--md-out", help="Write markdown report to this path")
    args = ap.parse_args()

    started = datetime.now(timezone.utc).isoformat()
    dsn, dsn_source = resolve_dsn(args)
    if not dsn:
        print("ERROR: no Azure SQL connection string configured.", file=sys.stderr)
        print(
            "Set KORENET_SQL_CONNECTION_STRING (or SQL_CONNECTION_STRING / "
            "ConnectionStrings__SqlConnection / ConnectionStrings__FabricSqlDb / "
            "ConnectionStrings__KoreNetDb), or pass --dsn / --dsn-file.",
            file=sys.stderr,
        )
        print(
            "Resolution attempted: --dsn, --dsn-file, env vars "
            + ", ".join(DSN_ENV_VARS)
            + ", "
            + DSN_FILE_ENV,
            file=sys.stderr,
        )
        return 2

    schemas = [s.strip() for s in args.schemas.split(",") if s.strip()]
    table_filter = (
        [t.strip() for t in args.tables.split(",") if t.strip()]
        if args.tables
        else None
    )

    hits: List[RowHit] = []
    table_notes: Dict[str, str] = {}
    errors: List[str] = []

    try:
        conn = connect(dsn)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: could not connect to Azure SQL: {exc}", file=sys.stderr)
        return 3

    with conn.cursor() as cur:
        try:
            tables = discover_tables(cur, schemas, table_filter)
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: schema discovery failed: {exc}", file=sys.stderr)
            conn.close()
            return 3
        print(
            f"[scan] {len(tables)} candidate tables across schemas "
            f"{schemas} (dsn via {dsn_source})",
            file=sys.stderr,
        )
        for schema, table in tables:
            try:
                t_hits, note = scan_table(cur, schema, table, args.limit)
            except Exception as exc:  # noqa: BLE001
                t_hits, note = [], f"scan error: {exc}"
                errors.append(f"{schema}.{table}: {exc}")
            table_notes[f"{schema}.{table}"] = note
            hits.extend(t_hits)
            if t_hits:
                print(
                    f"[scan] {schema}.{table}: {len(t_hits)} flagged rows",
                    file=sys.stderr,
                )
    conn.close()

    rep = build_report(dsn_source, schemas, table_notes, hits, errors, started)
    md = render_markdown(rep)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=2, default=str), encoding="utf-8"
        )
        print(f"[scan] JSON report → {args.json_out}", file=sys.stderr)
    else:
        print(json.dumps(rep, indent=2, default=str))
    if args.md_out:
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
        print(f"[scan] Markdown report → {args.md_out}", file=sys.stderr)
    else:
        print("\n" + md, file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())

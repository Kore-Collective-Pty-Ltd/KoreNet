#!/usr/bin/env python3
"""Apply 4one7 FNB virtual card link to bryan@korenet.cloud (KoreNetProd migration SQL)."""
from __future__ import annotations
# RETIRED (fail-closed): ungated financial write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated financial write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
from _sql_env import connect, sql_connection_string  # noqa: E402

SQL_PATH = ROOT / "Fabric.Data/Migrations/20260525173000_Link4one7VirtualCardToBryanMaiden.sql"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--connection",
        default="",
        help="SQL Server connection string (or set KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print SQL only")
    args = parser.parse_args()

    sql = SQL_PATH.read_text(encoding="utf-8")
    if args.dry_run:
        print(sql)
        return 0

    try:
        conn_str = args.connection or sql_connection_string("FABRIC_DB_CONNECTION")
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    with connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()

    print("Linked CARD-202605210511357075 to bryan@korenet.cloud")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

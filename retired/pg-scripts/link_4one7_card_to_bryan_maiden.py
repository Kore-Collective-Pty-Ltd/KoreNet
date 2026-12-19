<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply 4one7 FNB virtual card link to bryan@korenet.cloud (Fabric DB migration SQL)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_PATH = (
    ROOT / "Fabric.Data/Migrations/20260525173000_Link4one7VirtualCardToBryanMaiden.sql"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--connection",
        default=os.environ.get(
            "FABRIC_DB_CONNECTION", os.environ.get("DATABASE_URL", "")
        ),
        help="PostgreSQL connection string (or set FABRIC_DB_CONNECTION / DATABASE_URL)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print SQL only")
    args = parser.parse_args()

    sql = SQL_PATH.read_text(encoding="utf-8")
    if args.dry_run:
        print(sql)
        return 0

    if not args.connection:
        print(
            "Set FABRIC_DB_CONNECTION or DATABASE_URL, or pass --connection",
            file=sys.stderr,
        )
        return 1

    try:
        import psycopg2  # type: ignore
    except ImportError:
        print("pip install psycopg2-binary", file=sys.stderr)
        return 1

    with psycopg2.connect(args.connection) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()

    print("Linked CARD-202605210511357075 to bryan@korenet.cloud")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Apply 4one7 FNB virtual card link to bryan@korenet.cloud (Fabric DB migration SQL)."""
from __future__ import annotations
# RETIRED (fail-closed): ungated card-pairing write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated card-pairing write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_PATH = (
    ROOT / "Fabric.Data/Migrations/20260525173000_Link4one7VirtualCardToBryanMaiden.sql"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--connection",
        default=os.environ.get(
            "FABRIC_DB_CONNECTION", os.environ.get("DATABASE_URL", "")
        ),
        help="PostgreSQL connection string (or set FABRIC_DB_CONNECTION / DATABASE_URL)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print SQL only")
    args = parser.parse_args()

    sql = SQL_PATH.read_text(encoding="utf-8")
    if args.dry_run:
        print(sql)
        return 0

    if not args.connection:
        print(
            "Set FABRIC_DB_CONNECTION or DATABASE_URL, or pass --connection",
            file=sys.stderr,
        )
        return 1

    try:
        import psycopg2  # type: ignore
    except ImportError:
        print("pip install psycopg2-binary", file=sys.stderr)
        return 1

    with psycopg2.connect(args.connection) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()

    print("Linked CARD-202605210511357075 to bryan@korenet.cloud")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

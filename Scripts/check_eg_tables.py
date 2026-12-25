"""Read-only inventory of Azure SQL tables and migration records."""

from __future__ import annotations

import argparse
from typing import Sequence

from _sql_env import connect


def main(argv: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME"
            )
            print("tables:", [row[0] for row in cur.fetchall()])
            try:
                cur.execute(
                    "SELECT MigrationId FROM dbo.__EFMigrationsHistory "
                    "ORDER BY MigrationId"
                )
                print("migrations:", [row[0] for row in cur.fetchall()])
            except Exception as exc:
                print("history:", exc)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

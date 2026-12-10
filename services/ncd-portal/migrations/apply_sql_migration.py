#!/usr/bin/env python3
"""Apply a GO-batch-separated .sql migration to the configured SQL writer DB.

Usage (in-cluster or wherever NCD_SQL_WRITER_CONNECTION_STRING is set):

    python migrations/apply_sql_migration.py \
        migrations/20261109_euroclear_governance_mssql.sql

Splits the file on standalone GO lines (pyodbc cannot execute GO), runs each
non-empty batch, and commits. Idempotent migrations are re-runnable.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ncd_sql_store  # noqa: E402


def split_batches(sql: str):
    return [
        b.strip()
        for b in re.split(r"(?im)^\s*GO\s*;?\s*$", sql)
        if b.strip()
    ]


def main(path: str) -> int:
    with open(path, "r", encoding="utf-8-sig") as fh:
        batches = split_batches(fh.read())
    if not batches:
        print("no batches found", file=sys.stderr)
        return 2
    store = ncd_sql_store.from_env()
    conn = store.connect()
    try:
        cursor = conn.cursor()
        for i, batch in enumerate(batches, 1):
            try:
                cursor.execute(batch)
                print(f"batch {i}/{len(batches)} ok")
            except Exception as exc:
                print(f"batch {i}/{len(batches)} FAILED: {exc}", file=sys.stderr)
                conn.rollback()
                return 1
        conn.commit()
    finally:
        conn.close()
    print(f"applied {len(batches)} batches from {os.path.basename(path)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

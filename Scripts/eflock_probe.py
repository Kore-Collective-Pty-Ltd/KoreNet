#!/usr/bin/env python3
"""Read-only __EFMigrationsLock probe for KoreNetProd."""
import datetime
import sys

sys.path.insert(0, "Scripts")
import azure_sql_test_db as sql


def main():
    conn = sql.connect("KoreNetProd")
    cur = conn.cursor()
    rows = cur.execute(
        """
        SELECT request_status, COUNT(*)
        FROM sys.dm_tran_locks
        WHERE resource_type='APPLICATION'
          AND resource_description LIKE '%__EFMigrationsLock%'
        GROUP BY request_status
        """
    ).fetchall()
    print(datetime.datetime.now(datetime.UTC).isoformat(), "lock", dict((r[0], r[1]) for r in rows))
    holders = cur.execute(
        """
        SELECT TOP 5 l.request_session_id, s.host_name, s.status, s.open_transaction_count,
               (SELECT COUNT(*) FROM sys.dm_exec_requests r WHERE r.session_id=l.request_session_id)
        FROM sys.dm_tran_locks l
        JOIN sys.dm_exec_sessions s ON s.session_id=l.request_session_id
        WHERE l.resource_type='APPLICATION'
          AND l.resource_description LIKE '%__EFMigrationsLock%'
          AND l.request_status='GRANT'
        """
    ).fetchall()
    for row in holders:
        print("holder", tuple(row))
    conn.close()


if __name__ == "__main__":
    main()

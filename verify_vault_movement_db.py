#!/usr/bin/env python3
"""
Verify vault fund movement by checking the SQL Server / Azure SQL database
directly.
"""
import os
import sys
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent
if str(_REPO_ROOT / "Scripts") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "Scripts"))

from _sql_env import connect, try_sql_connection_string  # noqa: E402

VAULT_ID = "KoreNet-Treasury-Primary"
TRANSACTION_ID = "01112502/01140001-840c-0a1b-03e8-00010e3d41c0"
EXPECTED_AMOUNT = 2000000000.00


def connect_db():
    """Connect to the SQL Server database via the shared env resolver."""
    try:
        conn = connect(timeout=10)
        return conn
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        return None


def check_vault_balance(conn):
    """Check current vault balance"""
    try:
        with conn.dict_cursor() as cur:
            # Try multiple table names
            queries = [
                "SELECT * FROM vaults WHERE vault_id = %s OR vault_name = %s",
                "SELECT * FROM vault WHERE vault_id = %s OR vault_name = %s",
                "SELECT * FROM korevault WHERE vault_id = %s OR vault_name = %s",
                "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME LIKE '%vault%'",
            ]

            for query in queries:
                try:
                    if "%s" in query:
                        cur.execute(query, (VAULT_ID, VAULT_ID))
                    else:
                        cur.execute(query)
                    results = cur.fetchall()
                    if results:
                        print(f"✓ Query successful: {query}")
                        print(
                            f"Results: {json.dumps([dict(r) for r in results], indent=2, default=str)}"
                        )
                        return results
                except Exception as e:
                    print(f"Query failed: {query[:100]}... - {e}")

            return None
    except Exception as e:
        print(f"✗ Error checking vault balance: {e}")
        return None


def check_transactions(conn):
    """Check recent transactions"""
    try:
        with conn.dict_cursor() as cur:
            yesterday = datetime.now(timezone.utc) - timedelta(hours=24)

            queries = [
                (
                    "SELECT * FROM transactions WHERE transaction_id = %s OR reference LIKE %s",
                    (TRANSACTION_ID, f"%{TRANSACTION_ID}%"),
                ),
                (
                    "SELECT * FROM payments WHERE transaction_id = %s OR payment_id LIKE %s",
                    (TRANSACTION_ID, "%01112502%"),
                ),
                (
                    "SELECT * FROM escrow_transactions WHERE transaction_id = %s",
                    (TRANSACTION_ID,),
                ),
                (
                    "SELECT * FROM vault_transactions WHERE vault_id = %s AND created_at > %s",
                    (VAULT_ID, yesterday.isoformat()),
                ),
                (
                    "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_NAME LIKE '%transaction%' OR TABLE_NAME LIKE '%payment%' "
                    "OR TABLE_NAME LIKE '%escrow%'",
                    None,
                ),
            ]

            for query, params in queries:
                try:
                    if params:
                        cur.execute(query, params)
                    else:
                        cur.execute(query)
                    results = cur.fetchall()
                    if results:
                        print(f"✓ Query successful: {query[:100]}...")
                        print(
                            f"Results: {json.dumps([dict(r) for r in results], indent=2, default=str)}"
                        )
                        return results
                except Exception as e:
                    print(f"Query failed: {query[:100]}... - {e}")

            return None
    except Exception as e:
        print(f"✗ Error checking transactions: {e}")
        return None


def check_swift_messages(conn):
    """Check SWIFT MT103 messages"""
    try:
        with conn.dict_cursor() as cur:
            queries = [
                "SELECT * FROM swift_messages WHERE transaction_id = %s",
                "SELECT * FROM mt103_messages WHERE transaction_id = %s",
                "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME LIKE '%swift%'",
            ]

            for query in queries:
                try:
                    if "%s" in query:
                        cur.execute(query, (TRANSACTION_ID,))
                    else:
                        cur.execute(query)
                    results = cur.fetchall()
                    if results:
                        print(f"✓ Query successful: {query[:100]}...")
                        print(
                            f"Results: {json.dumps([dict(r) for r in results], indent=2, default=str)}"
                        )
                        return results
                except Exception as e:
                    print(f"Query failed: {query[:100]}... - {e}")

            return None
    except Exception as e:
        print(f"✗ Error checking SWIFT messages: {e}")
        return None


def list_all_tables(conn):
    """List all tables in database"""
    try:
        with conn.dict_cursor() as cur:
            cur.execute(
                """
                SELECT TABLE_SCHEMA AS table_schema, TABLE_NAME AS table_name
                FROM INFORMATION_SCHEMA.TABLES
                ORDER BY TABLE_SCHEMA, TABLE_NAME
            """
            )
            tables = cur.fetchall()
            print("\n✓ Available tables in database:")
            for table in tables:
                print(f"  - {table['table_schema']}.{table['table_name']}")
            return tables
    except Exception as e:
        print(f"✗ Error listing tables: {e}")
        return None


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("KORENET DATABASE VERIFICATION - DIRECT LEDGER CHECK")
    print("=" * 80)
    print(f"Vault ID: {VAULT_ID}")
    print(f"Transaction ID: {TRANSACTION_ID}")
    print(f"Expected Debit: ${EXPECTED_AMOUNT:,.2f} USD")
    print("=" * 80)

    if not try_sql_connection_string():
        print("\n✗ No SQL Server connection string resolvable")
        print(
            "Set KORENET_SQL_CONNECTION_STRING / SQL_CONNECTION_STRING / "
            "ConnectionStrings__* (Postgres variables are not honoured)"
        )
        sys.exit(1)

    conn = connect_db()
    if not conn:
        print("\n✗ Failed to connect to database")
        sys.exit(1)

    print("\n✓ Database connection successful")

    print("\n" + "=" * 80)
    print("LISTING ALL TABLES")
    print("=" * 80)
    tables = list_all_tables(conn)

    print("\n" + "=" * 80)
    print("CHECKING VAULT BALANCE")
    print("=" * 80)
    vault_balance = check_vault_balance(conn)

    print("\n" + "=" * 80)
    print("CHECKING TRANSACTIONS")
    print("=" * 80)
    transactions = check_transactions(conn)

    print("\n" + "=" * 80)
    print("CHECKING SWIFT MESSAGES")
    print("=" * 80)
    swift_messages = check_swift_messages(conn)

    conn.close()

    print("\n\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)
    print(f"Database Connection: ✓ SUCCESS")
    print(f"Tables Listed: {'✓ YES' if tables else '✗ NO'}")
    print(f"Vault Balance Retrieved: {'✓ YES' if vault_balance else '✗ NO'}")
    print(f"Transactions Retrieved: {'✓ YES' if transactions else '✗ NO'}")
    print(f"SWIFT Messages Retrieved: {'✓ YES' if swift_messages else '✗ NO'}")
    print("=" * 80)

    if not vault_balance and not transactions and not swift_messages:
        print("\n⚠ NO EVIDENCE OF FUND MOVEMENT FOUND")
        print("The $2B USD escrow settlement did NOT move funds from the vault")
        print("The Quantum Postman API response was likely a mock/test response")

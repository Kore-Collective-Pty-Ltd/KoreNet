#!/usr/bin/env python3
"""
Verify vault fund movement by checking PostgreSQL database directly
"""
import os
import sys
import json
from datetime import datetime, timedelta, timezone

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    print("Installing psycopg2...")
    os.system("pip3 install psycopg2-binary > /dev/null 2>&1")
    import psycopg2
    from psycopg2.extras import RealDictCursor

# Database connection details from AKS secrets
DB_HOST = os.getenv("KORENET_PG_HOST", os.getenv("POSTGRES_HOST", "korenetprog.postgres.database.azure.com"))
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "korenet_fabric")
DB_USER = os.getenv("POSTGRES_USER", "korenet")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD")

VAULT_ID = "KoreNet-Treasury-Primary"
TRANSACTION_ID = "01112502/01140001-840c-0a1b-03e8-00010e3d41c0"
EXPECTED_AMOUNT = 2000000000.00


def connect_db():
    """Connect to PostgreSQL database"""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=10,
        )
        return conn
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        return None


def check_vault_balance(conn):
    """Check current vault balance"""
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Try multiple table names
            queries = [
                f"SELECT * FROM vaults WHERE vault_id = '{VAULT_ID}' OR vault_name = '{VAULT_ID}'",
                f"SELECT * FROM vault WHERE vault_id = '{VAULT_ID}' OR vault_name = '{VAULT_ID}'",
                f"SELECT * FROM korevault WHERE vault_id = '{VAULT_ID}' OR vault_name = '{VAULT_ID}'",
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE '%vault%'",
            ]

            for query in queries:
                try:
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
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Get timestamp for last 24 hours
            yesterday = datetime.now(timezone.utc) - timedelta(hours=24)

            queries = [
                f"SELECT * FROM transactions WHERE transaction_id = '{TRANSACTION_ID}' OR reference LIKE '%{TRANSACTION_ID}%'",
                f"SELECT * FROM payments WHERE transaction_id = '{TRANSACTION_ID}' OR payment_id LIKE '%01112502%'",
                f"SELECT * FROM escrow_transactions WHERE transaction_id = '{TRANSACTION_ID}'",
                f"SELECT * FROM vault_transactions WHERE vault_id = '{VAULT_ID}' AND created_at > '{yesterday.isoformat()}'",
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND (table_name LIKE '%transaction%' OR table_name LIKE '%payment%' OR table_name LIKE '%escrow%')",
            ]

            for query in queries:
                try:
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
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            queries = [
                f"SELECT * FROM swift_messages WHERE transaction_id = '{TRANSACTION_ID}'",
                f"SELECT * FROM mt103_messages WHERE transaction_id = '{TRANSACTION_ID}'",
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE '%swift%'",
            ]

            for query in queries:
                try:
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
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                ORDER BY table_name
            """
            )
            tables = cur.fetchall()
            print("\n✓ Available tables in database:")
            for table in tables:
                print(f"  - {table['table_name']}")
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
    print(f"Database: {DB_HOST}:{DB_PORT}/{DB_NAME}")
    print("=" * 80)

    if not DB_PASSWORD:
        print("\n✗ POSTGRES_PASSWORD environment variable not set")
        print("Cannot connect to database without password")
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

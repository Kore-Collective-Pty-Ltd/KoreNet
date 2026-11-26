#!/usr/bin/env python3
"""
Execute vault pairing INSERT statements directly in PostgreSQL
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import hashlib
import hmac
import os
import sys
from datetime import datetime

import psycopg2
import requests

USERNAME = os.getenv("KORENET_PG_USER") or os.getenv("KORENET_DB_USER")
if not USERNAME:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
# W26 credential scrub: password must come from env / Key Vault — fail closed.
PASSWORD = os.getenv("KORENET_PG_PASSWORD") or os.getenv("KORENET_DB_PASSWORD")
if not PASSWORD:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
DATABASE = "korenet_fabric"
PORT = 5432

HOST = "korenetprog.postgres.database.azure.com"

SQL_FILE = "Complete_Investec_Deliverables_Final/vault_bank_pairings_insert.sql"


def connect_to_database():
    """Connect to PostgreSQL database"""
    try:
        print(f"Connecting to {HOST}...")
        conn = psycopg2.connect(
            host=HOST,
            port=PORT,
            user=USERNAME,
            password=PASSWORD,
            database=DATABASE,
            connect_timeout=30,
            sslmode="require",
        )
        print(f"✓ Successfully connected to {HOST}")
        return conn
    except psycopg2.OperationalError as e:
        print(f"✗ Failed to connect: {e}")
        return None
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        return None


def create_table_if_not_exists(conn):
    """Create BankAccountPairings table if it doesn't exist"""
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS "BankAccountPairings" (
        "Id" VARCHAR(34) PRIMARY KEY,
        "VaultId" VARCHAR(34) NOT NULL,
        "BankName" VARCHAR(255) NOT NULL,
        "SwiftCode" VARCHAR(50),
        "RoutingNumber" VARCHAR(50),
        "IBAN" VARCHAR(50),
        "AccountNumber" VARCHAR(50),
        "AuthorizedSigners" TEXT,
        "Jurisdiction" VARCHAR(50),
        "IsActive" BOOLEAN DEFAULT TRUE,
        "CreatedAt" TIMESTAMP NOT NULL,
        "LastModified" TIMESTAMP NOT NULL,
        "IsGlobalCollateralAccount" BOOLEAN DEFAULT FALSE,
        "IsNostroAccount" BOOLEAN DEFAULT FALSE,
        "IsInfinityAccount" BOOLEAN DEFAULT FALSE,
        "CollateralAccountType" VARCHAR(100),
        "NostroAccountReference" VARCHAR(100),
        "EscrowEnabled" BOOLEAN DEFAULT TRUE,
        "LedgerSyncEnabled" BOOLEAN DEFAULT TRUE,
        "STPEnabled" BOOLEAN DEFAULT TRUE,
        "MoneyCreationEnabled" BOOLEAN DEFAULT TRUE,
        "GoldCertificatesEnabled" BOOLEAN DEFAULT TRUE
    );
    """

    try:
        cursor = conn.cursor()
        cursor.execute(create_table_sql)
        conn.commit()
        print("✓ BankAccountPairings table created/verified")
        cursor.close()
        return True
    except Exception as e:
        print(f"✗ Failed to create table: {e}")
        return False


def execute_inserts(conn, sql_file):
    """Execute INSERT statements from SQL file"""
    try:
        print(f"\nReading SQL file: {sql_file}")
        with open(sql_file, "r") as f:
            sql_content = f.read()

        print(f"✓ SQL file loaded ({len(sql_content)} bytes)")

        cursor = conn.cursor()

        print("\nExecuting INSERT statements...")
        cursor.execute(sql_content)
        conn.commit()

        print(f"✓ INSERT statements executed successfully")

        cursor.execute('SELECT COUNT(*) FROM "BankAccountPairings";')
        count = cursor.fetchone()[0]
        print(f"✓ Total vault pairings in database: {count}")

        cursor.execute(
            'SELECT "Id", "VaultId", "BankName", "AccountNumber" FROM "BankAccountPairings" LIMIT 5;'
        )
        records = cursor.fetchall()
        print("\nSample records:")
        for record in records:
            print(f"  - {record[0]}: {record[1]} -> {record[2]} ({record[3]})")

        cursor.close()
        return count

    except Exception as e:
        print(f"✗ Failed to execute INSERTs: {e}")
        import traceback

        traceback.print_exc()
        return None


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    print("=" * 60)
    print("Vault Pairing PostgreSQL Deployment")
    print("=" * 60)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Host: {HOST}")
    print(f"Database: {DATABASE}")
    print(f"Username: {USERNAME}")
    print(f"SQL File: {SQL_FILE}")
    print("=" * 60)
    print()

    conn = connect_to_database()
    if not conn:
        print("\n✗ Failed to connect to PostgreSQL database")
        sys.exit(1)

    try:
        print("\nCreating table if not exists...")
        if not create_table_if_not_exists(conn):
            sys.exit(1)

        count = execute_inserts(conn, SQL_FILE)
        if count is None:
            sys.exit(1)

        print("\n" + "=" * 60)
        print(f"DEPLOYMENT COMPLETE! {count} vault pairings deployed.")
        print("=" * 60)

    finally:
        conn.close()
        print("\n✓ Database connection closed")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    main()

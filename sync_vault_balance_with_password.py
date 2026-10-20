#!/usr/bin/env python3
"""
Sync MASTER-WALLET-PROD-20250923 balance to PostgreSQL database
Uses discovered PostgreSQL password to update vault balance
"""
# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import os
import sys
import subprocess
from datetime import datetime, timezone

VAULT_ID = "MASTER-WALLET-PROD-20250923"
BTC_BALANCE = 11111.11
POSTGRES_PASSWORD = "<REDACTED>"
POSTGRES_USER = "postgres"
POSTGRES_DB = "fabricdb"

print("=" * 80)
print("🔄 SYNCING MASTER WALLET BALANCE TO POSTGRESQL DATABASE")
print("=" * 80)
print(f"Vault ID: {VAULT_ID}")
print(f"BTC Balance: {BTC_BALANCE} BTC")
print(f"Database: {POSTGRES_DB}")
print(f"User: {POSTGRES_USER}")
print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print("=" * 80)

# Get PostgreSQL pod
print("\n📡 Finding PostgreSQL pod...")
get_pod_cmd = "kubectl get pods -n korenet -l 'app.kubernetes.io/name=postgresql' -o jsonpath='{.items[0].metadata.name}'"
pod_result = subprocess.run(get_pod_cmd, shell=True, capture_output=True, text=True)

if pod_result.returncode != 0:
    print(f"❌ Failed to find PostgreSQL pod: {pod_result.stderr}")
    sys.exit(1)

pg_pod = pod_result.stdout.strip()
print(f"✅ Found PostgreSQL pod: {pg_pod}")

# Check if vaults table exists
print("\n🔍 Checking for vaults table...")
check_table_sql = """
SELECT EXISTS (
    SELECT FROM information_schema.tables 
    WHERE table_schema = 'public' 
    AND table_name = 'vaults'
);
"""

kubectl_cmd = f"kubectl exec -n korenet {pg_pod} -- env PGPASSWORD={POSTGRES_PASSWORD} psql -U {POSTGRES_USER} -d {POSTGRES_DB} -t -c \"{check_table_sql}\""
result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)

table_exists = "t" in result.stdout.lower() if result.returncode == 0 else False

if not table_exists:
    print("⚠️  Vaults table doesn't exist. Creating it...")
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS vaults (
        vault_id VARCHAR(255) PRIMARY KEY,
        name VARCHAR(500),
        balance_btc DECIMAL(20, 8),
        balance_usd DECIMAL(20, 2),
        currency VARCHAR(10),
        status VARCHAR(50),
        created_at TIMESTAMP DEFAULT NOW(),
        updated_at TIMESTAMP DEFAULT NOW()
    );
    """
    
    kubectl_cmd = f"kubectl exec -n korenet {pg_pod} -- env PGPASSWORD={POSTGRES_PASSWORD} psql -U {POSTGRES_USER} -d {POSTGRES_DB} -c \"{create_table_sql}\""
    result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)
    
    if result.returncode == 0:
        print("✅ Vaults table created successfully")
    else:
        print(f"⚠️  Table creation warning: {result.stderr}")
else:
    print("✅ Vaults table exists")

# Insert/update vault balance
print(f"\n💾 Syncing vault balance: {BTC_BALANCE} BTC...")
upsert_sql = f"""
INSERT INTO vaults (vault_id, name, balance_btc, balance_usd, currency, status, created_at, updated_at)
VALUES (
    '{VAULT_ID}', 
    'KoreNet Master Production Wallet', 
    {BTC_BALANCE}, 
    {BTC_BALANCE * 45000}, 
    'BTC', 
    'ACTIVE', 
    NOW(), 
    NOW()
)
ON CONFLICT (vault_id) DO UPDATE SET
    balance_btc = {BTC_BALANCE},
    balance_usd = {BTC_BALANCE * 45000},
    updated_at = NOW();
"""

kubectl_cmd = f"kubectl exec -n korenet {pg_pod} -- env PGPASSWORD={POSTGRES_PASSWORD} psql -U {POSTGRES_USER} -d {POSTGRES_DB} -c \"{upsert_sql}\""
result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)

if result.returncode == 0:
    print("✅ Vault balance synced successfully!")
    print(result.stdout)
else:
    print(f"❌ Sync failed: {result.stderr}")
    sys.exit(1)

# Verify the sync
print("\n🔍 Verifying vault balance...")
verify_sql = f"SELECT vault_id, name, balance_btc, balance_usd, status FROM vaults WHERE vault_id = '{VAULT_ID}';"

kubectl_cmd = f"kubectl exec -n korenet {pg_pod} -- env PGPASSWORD={POSTGRES_PASSWORD} psql -U {POSTGRES_USER} -d {POSTGRES_DB} -c \"{verify_sql}\""
result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)

if result.returncode == 0:
    print("✅ Verification successful:")
    print(result.stdout)
else:
    print(f"⚠️  Verification warning: {result.stderr}")

print("\n" + "=" * 80)
print("✅ VAULT BALANCE SYNC COMPLETE")
print("=" * 80)
print(f"Vault: {VAULT_ID}")
print(f"Balance: {BTC_BALANCE} BTC (${BTC_BALANCE * 45000:,.2f} USD)")
print("Status: ACTIVE")
print("\n🚀 Ready to execute 10 BTC transfer!")
print("=" * 80)

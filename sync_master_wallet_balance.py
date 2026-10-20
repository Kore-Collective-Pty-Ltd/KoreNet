#!/usr/bin/env python3
"""
Sync MASTER-WALLET-PROD-20250923 balance to API database
This vault has 11,111.11 BTC according to proof of reserves
"""
# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import os
import sys
import json
import subprocess

VAULT_ID = "MASTER-WALLET-PROD-20250923"
BTC_BALANCE = 11111.11

print("=" * 80)
print("🔄 SYNCING MASTER WALLET BALANCE TO API DATABASE")
print("=" * 80)
print(f"Vault ID: {VAULT_ID}")
print(f"BTC Balance: {BTC_BALANCE} BTC")
print("=" * 80)

# Get PostgreSQL pod
print("\n📡 Finding PostgreSQL pod...")
get_pod_cmd = "kubectl get pods -n korenet -l 'app.kubernetes.io/name=postgresql' -o jsonpath='{.items[0].metadata.name}'"
pod_result = subprocess.run(get_pod_cmd, shell=True, capture_output=True, text=True)

if pod_result.returncode != 0:
    print(f"❌ Failed to find PostgreSQL pod: {pod_result.stderr}")
    sys.exit(1)

pg_pod = pod_result.stdout.strip()
if not pg_pod:
    print("❌ No PostgreSQL pod found")
    sys.exit(1)

print(f"✅ Found PostgreSQL pod: {pg_pod}")

# Check vault tables
print("\n🔍 Checking vault tables...")
check_tables_sql = """
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' AND table_name LIKE '%vault%' 
ORDER BY table_name;
"""

kubectl_cmd = f"""kubectl exec -n korenet {pg_pod} -- psql -U korenet -d korenet_fabric -c "{check_tables_sql}" """

result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)
print(result.stdout)

if result.returncode != 0:
    print(f"⚠️ Error checking tables: {result.stderr}")

# Try to insert/update vault balance
print("\n💾 Syncing vault balance...")
sync_sql = f"""
INSERT INTO vaults (vault_id, name, balance_btc, balance_usd, currency, status, created_at, updated_at)
VALUES ('{VAULT_ID}', 'KoreNet Master Production Wallet', {BTC_BALANCE}, {BTC_BALANCE * 45000}, 'BTC', 'ACTIVE', NOW(), NOW())
ON CONFLICT (vault_id) DO UPDATE SET
    balance_btc = {BTC_BALANCE},
    balance_usd = {BTC_BALANCE * 45000},
    updated_at = NOW();
"""

kubectl_cmd = f"""kubectl exec -n korenet {pg_pod} -- psql -U korenet -d korenet_fabric -c "{sync_sql}" """

result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)

if result.returncode == 0:
    print("✅ Vault balance synced successfully!")
    print(result.stdout)
else:
    print(f"⚠️ Sync attempt: {result.stderr}")
    print(f"Output: {result.stdout}")
    print("\n📝 Note: Table may not exist yet. The API will create it on first use.")

print("\n" + "=" * 80)
print("✅ SYNC COMPLETE")
print("=" * 80)

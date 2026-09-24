#!/usr/bin/env python3
"""
Global Vault Inventory Script - Database Direct
Fetches vault inventory directly from PostgreSQL database
NO MOCKS - Production mode only
"""

import os
import sys
import json
import csv
import subprocess
from datetime import datetime, timezone
from typing import List, Dict, Any

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"

def fetch_vaults_from_database() -> List[Dict[str, Any]]:
    """Fetch vault inventory directly from PostgreSQL database"""
    print("\n📊 Fetching vault inventory from PostgreSQL database (authoritative source)")
    
    try:
        cmd = [
            'kubectl', 'exec', '-n', 'korenet-prod', 'postgres-0', '--',
            'psql', '-U', 'korenet', '-d', 'korenet', '-t', '-A', '-F', '|',
            '-c', 'SELECT "Id", "VaultType", "Balance", "Currency", "EncryptedOwnerId", "VaultName", "CreatedAt" FROM "Vaults" ORDER BY "CreatedAt" DESC;'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode != 0:
            raise Exception(f"Database query failed: {result.stderr}")
        
        vaults = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
                
            parts = line.split('|')
            if len(parts) >= 7:
                vault_id, vault_type, balance, currency, owner, name, created_at = parts[:7]
                
                vaults.append({
                    'vault_id': vault_id.strip(),
                    'vault_type': int(vault_type.strip()) if vault_type.strip().isdigit() else 0,
                    'balance': float(balance.strip()) if balance.strip() else 0.0,
                    'currency': currency.strip(),
                    'owner_id': owner.strip(),
                    'vault_name': name.strip(),
                    'created_at': created_at.strip()
                })
        
        print(f"✅ Fetched {len(vaults)} vaults from PostgreSQL database")
        return vaults
        
    except Exception as e:
        print(f"❌ Database query failed: {str(e)}")
        if PRODUCTION_MODE:
            raise
        return []

def generate_inventory_report(vaults: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate comprehensive inventory report"""
    print("\n" + "="*80)
    print("📊 INVENTORY REPORT GENERATION")
    print("="*80)
    
    vaults_by_type = {}
    for vault in vaults:
        vault_type = vault.get("vault_type", 0)
        type_name = {0: "Standard", 1: "PayLockX", 2: "Institutional", 3: "Sovereign", 4: "Reserve", 5: "Perpetual", 6: "Callable"}.get(vault_type, f"Type{vault_type}")
        if type_name not in vaults_by_type:
            vaults_by_type[type_name] = []
        vaults_by_type[type_name].append(vault)
    
    total_vaults = len(vaults)
    total_balance_by_currency = {}
    
    for vault in vaults:
        currency = vault.get("currency", "UNKNOWN")
        balance = vault.get("balance", 0)
        if currency not in total_balance_by_currency:
            total_balance_by_currency[currency] = 0
        total_balance_by_currency[currency] += balance
    
    report = {
        "inventory_timestamp": datetime.now(timezone.utc).isoformat(),
        "production_mode": PRODUCTION_MODE,
        "data_source": "PostgreSQL Database",
        "total_vaults": total_vaults,
        "vaults_by_type": {k: len(v) for k, v in vaults_by_type.items()},
        "total_balance_by_currency": total_balance_by_currency,
        "vaults": vaults
    }
    
    print(f"\n✅ Total Vaults: {total_vaults}")
    for vault_type, count in report["vaults_by_type"].items():
        print(f"   📂 {vault_type}: {count}")
    
    print(f"\n💰 Total Balance by Currency:")
    for currency, balance in total_balance_by_currency.items():
        print(f"   {currency}: {balance:,.2f}")
    
    return report

def save_inventory(report: Dict[str, Any], output_dir: str = "docs/vaults/global_inventory"):
    """Save inventory to JSON and CSV files"""
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs("artifacts/inventory", exist_ok=True)
    
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    
    json_path = os.path.join(output_dir, f"global_vault_inventory_{timestamp_str}.json")
    with open(json_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\n✅ Saved JSON inventory: {json_path}")
    
    artifacts_json_path = "artifacts/inventory/vault_inventory_latest.json"
    with open(artifacts_json_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"✅ Saved artifacts inventory: {artifacts_json_path}")
    
    csv_path = os.path.join(output_dir, f"global_vault_inventory_{timestamp_str}.csv")
    with open(csv_path, "w", newline="") as f:
        if len(report["vaults"]) > 0:
            fieldnames = list(report["vaults"][0].keys())
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(report["vaults"])
    print(f"✅ Saved CSV inventory: {csv_path}")
    
    txt_path = os.path.join(output_dir, f"global_vault_inventory_summary_{timestamp_str}.txt")
    with open(txt_path, "w") as f:
        f.write("="*80 + "\n")
        f.write("GLOBAL VAULT INVENTORY SUMMARY\n")
        f.write("="*80 + "\n\n")
        f.write(f"Timestamp: {report['inventory_timestamp']}\n")
        f.write(f"Production Mode: {report['production_mode']}\n")
        f.write(f"Data Source: {report['data_source']}\n")
        f.write(f"Total Vaults: {report['total_vaults']}\n\n")
        
        f.write("Vaults by Type:\n")
        for vault_type, count in report["vaults_by_type"].items():
            f.write(f"  {vault_type}: {count}\n")
        
        f.write("\nTotal Balance by Currency:\n")
        for currency, balance in report["total_balance_by_currency"].items():
            f.write(f"  {currency}: {balance:,.2f}\n")
    
    print(f"✅ Saved TXT summary: {txt_path}")

def main():
    """Main entry point"""
    print("\n" + "="*80)
    print("🌍 GLOBAL VAULT INVENTORY - DATABASE SOURCE")
    print("="*80)
    print(f"📅 Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"🔒 Production Mode: {PRODUCTION_MODE}")
    print("="*80)
    
    try:
        vaults = fetch_vaults_from_database()
        
        if not vaults:
            print("\n⚠️  No vaults found in database")
            return 1
        
        report = generate_inventory_report(vaults)
        save_inventory(report)
        
        print("\n" + "="*80)
        print("✅ GLOBAL VAULT INVENTORY COMPLETED SUCCESSFULLY")
        print("="*80)
        
        return 0
        
    except Exception as e:
        print(f"\n❌ INVENTORY FAILED: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())

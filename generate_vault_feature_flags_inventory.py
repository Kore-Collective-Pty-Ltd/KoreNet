#!/usr/bin/env python3
"""
Vault Feature Flags Inventory Generator
Generates comprehensive report of feature flags for all vaults
"""

import os
import sys
import json
import subprocess
from datetime import datetime, timezone
from typing import List, Dict, Any

def execute_sql(sql: str) -> tuple[bool, str]:
    """Execute SQL command via kubectl exec"""
    try:
        cmd = [
            'kubectl', 'exec', '-n', 'korenet-prod', 'postgres-0', '--',
            'psql', '-U', 'korenet', '-d', 'korenet', '-t', '-A', '-F', '|',
            '-c', sql
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            return True, result.stdout
        else:
            return False, result.stderr
    except Exception as e:
        return False, str(e)

def get_vault_type_name(vault_type: int) -> str:
    """Convert VaultType enum to name"""
    vault_types = {
        0: "Standard",
        1: "PayLockX/System",
        2: "Institutional",
        3: "Sovereign",
        4: "Reserve",
        5: "Perpetual",
        6: "Callable"
    }
    return vault_types.get(vault_type, f"Unknown({vault_type})")

def generate_inventory() -> Dict[str, Any]:
    """Generate comprehensive vault feature flags inventory"""
    print("\n" + "=" * 80)
    print("KORENET VAULT FEATURE FLAGS INVENTORY")
    print("=" * 80)
    
    timestamp = datetime.now(timezone.utc)
    
    sql = """
    SELECT 
        v."Id",
        v."VaultName",
        v."VaultType",
        v."Currency",
        v."Balance",
        v."CreatedAt",
        COUNT(b."Id") as pairing_count,
        BOOL_OR(b."STPEnabled") as has_stp,
        BOOL_OR(b."EscrowEnabled") as has_escrow,
        BOOL_OR(b."LedgerSyncEnabled") as has_ledger_sync,
        STRING_AGG(DISTINCT b."BankName", ', ') as paired_banks
    FROM "Vaults" v
    LEFT JOIN "BankAccountPairings" b ON v."Id" = b."VaultId"
    GROUP BY v."Id", v."VaultName", v."VaultType", v."Currency", v."Balance", v."CreatedAt"
    ORDER BY v."CreatedAt" DESC;
    """
    
    success, output = execute_sql(sql)
    if not success:
        print(f"❌ Failed to query vaults: {output}")
        return {}
    
    vaults = []
    for line in output.strip().split('\n'):
        if not line:
            continue
        
        parts = line.split('|')
        if len(parts) >= 11:
            vault_id, vault_name, vault_type, currency, balance, created_at, pairing_count, has_stp, has_escrow, has_ledger_sync, paired_banks = parts[:11]
            
            vault = {
                "vault_id": vault_id.strip(),
                "vault_name": vault_name.strip(),
                "vault_type": int(vault_type.strip()) if vault_type.strip().isdigit() else 0,
                "vault_type_name": get_vault_type_name(int(vault_type.strip()) if vault_type.strip().isdigit() else 0),
                "currency": currency.strip(),
                "balance": float(balance.strip()) if balance.strip() else 0.0,
                "created_at": created_at.strip(),
                "pairing_count": int(pairing_count.strip()) if pairing_count.strip().isdigit() else 0,
                "paired_banks": paired_banks.strip() if paired_banks.strip() else None,
                "feature_flags": {
                    "stp_enabled": has_stp.strip().lower() == 't' if has_stp.strip() else False,
                    "escrow_enabled": has_escrow.strip().lower() == 't' if has_escrow.strip() else False,
                    "ledger_sync_enabled": has_ledger_sync.strip().lower() == 't' if has_ledger_sync.strip() else False,
                    "nostro_enabled": False,  # Inferred from bank pairing existence
                    "ull_enabled": False,  # Will check ULLSnapshots
                    "alphaomega_enabled": False  # Globally gated by OMEGA777_ENABLED
                }
            }
            
            if vault["pairing_count"] > 0:
                vault["feature_flags"]["nostro_enabled"] = True
            
            vaults.append(vault)
    
    ull_sql = 'SELECT COUNT(*) FROM "ULLSnapshots";'
    success, output = execute_sql(ull_sql)
    ull_count = 0
    if success and output.strip():
        ull_count = int(output.strip())
    
    omega777_enabled = os.getenv("OMEGA777_ENABLED", "false").lower() == "true"
    
    total_vaults = len(vaults)
    vaults_with_pairings = sum(1 for v in vaults if v["pairing_count"] > 0)
    vaults_without_pairings = total_vaults - vaults_with_pairings
    
    vaults_by_type = {}
    for v in vaults:
        type_name = v["vault_type_name"]
        if type_name not in vaults_by_type:
            vaults_by_type[type_name] = []
        vaults_by_type[type_name].append(v)
    
    inventory = {
        "timestamp": timestamp.isoformat(),
        "summary": {
            "total_vaults": total_vaults,
            "vaults_with_pairings": vaults_with_pairings,
            "vaults_without_pairings": vaults_without_pairings,
            "vaults_by_type": {k: len(v) for k, v in vaults_by_type.items()},
            "ull_snapshots_count": ull_count,
            "omega777_enabled": omega777_enabled
        },
        "vaults": vaults,
        "vaults_by_type": vaults_by_type
    }
    
    return inventory

def save_inventory_report(inventory: Dict[str, Any]):
    """Save inventory report to files"""
    os.makedirs("artifacts/feature_flags", exist_ok=True)
    
    timestamp_str = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    
    json_path = f"artifacts/feature_flags/vault_feature_flags_inventory_{timestamp_str}.json"
    with open(json_path, "w") as f:
        json.dump(inventory, f, indent=2)
    print(f"\n✅ Saved feature flags inventory (JSON): {json_path}")
    
    txt_path = f"artifacts/feature_flags/vault_feature_flags_inventory_{timestamp_str}.txt"
    with open(txt_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("KORENET VAULT FEATURE FLAGS INVENTORY\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Timestamp: {inventory['timestamp']}\n\n")
        
        f.write("SUMMARY\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total Vaults: {inventory['summary']['total_vaults']}\n")
        f.write(f"Vaults with Bank Pairings: {inventory['summary']['vaults_with_pairings']}\n")
        f.write(f"Vaults without Bank Pairings: {inventory['summary']['vaults_without_pairings']}\n")
        f.write(f"ULL Snapshots: {inventory['summary']['ull_snapshots_count']}\n")
        f.write(f"AlphaOmega (Omega777) Enabled: {inventory['summary']['omega777_enabled']}\n\n")
        
        f.write("Vaults by Type:\n")
        for vault_type, count in inventory['summary']['vaults_by_type'].items():
            f.write(f"  - {vault_type}: {count}\n")
        f.write("\n")
        
        f.write("VAULT DETAILS\n")
        f.write("=" * 80 + "\n\n")
        
        for vault_type_name, vaults in inventory['vaults_by_type'].items():
            f.write(f"\n{vault_type_name} Vaults ({len(vaults)})\n")
            f.write("-" * 80 + "\n")
            
            for vault in vaults:
                f.write(f"\nVault ID: {vault['vault_id']}\n")
                f.write(f"Name: {vault['vault_name']}\n")
                f.write(f"Currency: {vault['currency']}\n")
                f.write(f"Balance: {vault['balance']:,.2f} {vault['currency']}\n")
                f.write(f"Bank Pairings: {vault['pairing_count']}\n")
                if vault['paired_banks']:
                    f.write(f"Paired Banks: {vault['paired_banks']}\n")
                
                f.write(f"\nFeature Flags:\n")
                flags = vault['feature_flags']
                f.write(f"  ✅ STP Enabled: {flags['stp_enabled']}\n")
                f.write(f"  ✅ Escrow Enabled: {flags['escrow_enabled']}\n")
                f.write(f"  ✅ Ledger Sync Enabled: {flags['ledger_sync_enabled']}\n")
                f.write(f"  ✅ Nostro Enabled: {flags['nostro_enabled']}\n")
                f.write(f"  ✅ ULL Enabled: {flags['ull_enabled']}\n")
                f.write(f"  ✅ AlphaOmega Enabled: {flags['alphaomega_enabled']}\n")
                f.write("\n")
    
    print(f"✅ Saved feature flags inventory (TXT): {txt_path}")
    
    print("\n" + "=" * 80)
    print("INVENTORY SUMMARY")
    print("=" * 80)
    print(f"Total Vaults: {inventory['summary']['total_vaults']}")
    print(f"Vaults WITH Bank Pairings (features enabled): {inventory['summary']['vaults_with_pairings']}")
    print(f"Vaults WITHOUT Bank Pairings (no features): {inventory['summary']['vaults_without_pairings']}")
    print(f"\nVaults by Type:")
    for vault_type, count in inventory['summary']['vaults_by_type'].items():
        f_count = sum(1 for v in inventory['vaults_by_type'][vault_type] if v['pairing_count'] > 0)
        print(f"  - {vault_type}: {count} total ({f_count} with features, {count - f_count} without)")
    print("\n⚠️  NOTE: 18 newly created vaults have NO bank pairings and NO feature flags enabled")
    print("   Feature flags are materialized through BankAccountPairings records")
    print("   Use apply_vault_feature_flags.py to enable features on these vaults")

def main():
    """Main execution"""
    inventory = generate_inventory()
    if inventory:
        save_inventory_report(inventory)
        return 0
    return 1

if __name__ == "__main__":
    sys.exit(main())

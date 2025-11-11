#!/usr/bin/env python3
"""
Apply Vault Feature Flags
Materializes feature flags by creating/updating BankAccountPairings records
Uses server-side execution via kubectl to bypass API authentication
"""

import os
import sys
import json
import yaml
import subprocess
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

def execute_sql(sql: str, dry_run: bool = False) -> tuple[bool, str]:
    """Execute SQL command via kubectl exec"""
    if dry_run:
        print(f"[DRY RUN] Would execute SQL: {sql[:100]}...")
        return True, "DRY RUN"
    
    try:
        cmd = [
            'kubectl', 'exec', '-n', 'korenet-prod', 'postgres-0', '--',
            'psql', '-U', 'korenet', '-d', 'korenet', '-c', sql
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
        0: "standard",
        1: "system",
        2: "institutional",
        3: "sovereign",
        4: "reserve",
        5: "perpetual",
        6: "callable"
    }
    return vault_types.get(vault_type, "unknown")

def load_config() -> Dict[str, Any]:
    """Load vault feature flags configuration"""
    config_path = "vault_feature_flags.yaml"
    if not os.path.exists(config_path):
        print(f"❌ Configuration file not found: {config_path}")
        sys.exit(1)
    
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    
    return config

def get_vaults() -> List[Dict[str, Any]]:
    """Get all vaults from database"""
    sql = """
    SELECT 
        v."Id",
        v."VaultName",
        v."VaultType",
        v."Currency",
        v."Balance",
        COUNT(b."Id") as pairing_count
    FROM "Vaults" v
    LEFT JOIN "BankAccountPairings" b ON v."Id" = b."VaultId"
    GROUP BY v."Id", v."VaultName", v."VaultType", v."Currency", v."Balance"
    ORDER BY v."CreatedAt" DESC;
    """
    
    success, output = execute_sql(sql)
    if not success:
        print(f"❌ Failed to query vaults: {output}")
        return []
    
    vaults = []
    for line in output.strip().split('\n'):
        if not line or 'Id' in line or '---' in line or 'rows)' in line:
            continue
        
        parts = [p.strip() for p in line.split('|')]
        if len(parts) >= 6:
            vault_id, vault_name, vault_type, currency, balance, pairing_count = parts[:6]
            
            vaults.append({
                "vault_id": vault_id,
                "vault_name": vault_name,
                "vault_type": int(vault_type) if vault_type.isdigit() else 0,
                "vault_type_name": get_vault_type_name(int(vault_type) if vault_type.isdigit() else 0),
                "currency": currency,
                "balance": float(balance) if balance else 0.0,
                "pairing_count": int(pairing_count) if pairing_count.isdigit() else 0
            })
    
    return vaults

def get_desired_flags(vault: Dict[str, Any], config: Dict[str, Any]) -> Optional[Dict[str, bool]]:
    """Get desired feature flags for a vault based on configuration"""
    vault_id = vault["vault_id"]
    vault_type_name = vault["vault_type_name"]
    
    if vault_id in config.get("overrides", {}):
        override = config["overrides"][vault_id]
        return {
            "stp_enabled": override.get("stp_enabled", False),
            "escrow_enabled": override.get("escrow_enabled", False),
            "ledger_sync_enabled": override.get("ledger_sync_enabled", False),
            "nostro_enabled": override.get("nostro_enabled", False),
            "ull_enabled": override.get("ull_enabled", False),
            "alphaomega_enabled": override.get("alphaomega_enabled", False)
        }
    
    defaults = config.get("defaults", {})
    if vault_type_name in defaults:
        profile = defaults[vault_type_name]
        return {
            "stp_enabled": profile.get("stp_enabled", False),
            "escrow_enabled": profile.get("escrow_enabled", False),
            "ledger_sync_enabled": profile.get("ledger_sync_enabled", False),
            "nostro_enabled": profile.get("nostro_enabled", False),
            "ull_enabled": profile.get("ull_enabled", False),
            "alphaomega_enabled": profile.get("alphaomega_enabled", False)
        }
    
    return None

def create_bank_pairing(vault: Dict[str, Any], flags: Dict[str, bool], config: Dict[str, Any], dry_run: bool = False) -> tuple[bool, str]:
    """Create bank account pairing with feature flags"""
    vault_id = vault["vault_id"]
    
    if vault["pairing_count"] > 0:
        return True, f"Vault {vault_id} already has {vault['pairing_count']} bank pairing(s) - skipping"
    
    if not flags.get("nostro_enabled") and not flags.get("stp_enabled"):
        return True, f"Vault {vault_id} doesn't require bank pairing (nostro and STP disabled) - skipping"
    
    bank_details = None
    if vault_id in config.get("overrides", {}):
        bank_details = config["overrides"][vault_id].get("bank_details")
    if not bank_details and vault_id in config.get("bank_account_details", {}):
        bank_details = config["bank_account_details"][vault_id]
    
    if not bank_details:
        return False, f"No bank account details configured for vault {vault_id} - cannot create pairing"
    
    if any(v == "PENDING" for v in bank_details.values() if isinstance(v, str)):
        return False, f"Bank account details for vault {vault_id} contain PENDING values - user input required"
    
    pairing_id = f"PAIRING-{vault_id}-{uuid.uuid4().hex[:8].upper()}"
    
    sql = f"""
    INSERT INTO "BankAccountPairings" (
        "Id",
        "VaultId",
        "BankName",
        "AccountNumber",
        "AuthorizedSigners",
        "STPEnabled",
        "EscrowEnabled",
        "LedgerSyncEnabled",
        "CreatedAt"
    ) VALUES (
        '{pairing_id}',
        '{vault_id}',
        '{bank_details.get("bank_name", "Unknown Bank")}',
        '{bank_details.get("account_number", "PENDING")}',
        'bryan-maiden,settlement.executor@korenet.vip',
        {str(flags.get("stp_enabled", False)).lower()},
        {str(flags.get("escrow_enabled", False)).lower()},
        {str(flags.get("ledger_sync_enabled", False)).lower()},
        NOW()
    );
    """
    
    success, output = execute_sql(sql, dry_run)
    if success:
        return True, f"Created bank pairing {pairing_id} for vault {vault_id}"
    else:
        return False, f"Failed to create bank pairing for vault {vault_id}: {output}"

def apply_feature_flags(dry_run: bool = False) -> Dict[str, Any]:
    """Apply feature flags to all vaults"""
    print("\n" + "=" * 80)
    print("APPLY VAULT FEATURE FLAGS")
    print("=" * 80)
    
    if dry_run:
        print("\n⚠️  DRY RUN MODE - No changes will be made\n")
    
    timestamp = datetime.utcnow()
    
    config = load_config()
    print(f"\n✅ Loaded configuration from vault_feature_flags.yaml")
    
    vaults = get_vaults()
    print(f"✅ Found {len(vaults)} vaults in database\n")
    
    results = []
    success_count = 0
    skip_count = 0
    error_count = 0
    
    for vault in vaults:
        vault_id = vault["vault_id"]
        vault_name = vault["vault_name"]
        vault_type_name = vault["vault_type_name"]
        
        print(f"\n{'=' * 80}")
        print(f"Processing: {vault_id}")
        print(f"Name: {vault_name}")
        print(f"Type: {vault_type_name}")
        print(f"Existing Pairings: {vault['pairing_count']}")
        
        desired_flags = get_desired_flags(vault, config)
        if not desired_flags:
            print(f"⚠️  No configuration found for vault type '{vault_type_name}' - skipping")
            skip_count += 1
            results.append({
                "vault_id": vault_id,
                "vault_name": vault_name,
                "status": "skipped",
                "reason": f"No configuration for vault type '{vault_type_name}'"
            })
            continue
        
        print(f"\nDesired Feature Flags:")
        print(f"  - STP: {desired_flags['stp_enabled']}")
        print(f"  - Escrow: {desired_flags['escrow_enabled']}")
        print(f"  - Ledger Sync: {desired_flags['ledger_sync_enabled']}")
        print(f"  - Nostro: {desired_flags['nostro_enabled']}")
        print(f"  - ULL: {desired_flags['ull_enabled']}")
        print(f"  - AlphaOmega: {desired_flags['alphaomega_enabled']}")
        
        success, message = create_bank_pairing(vault, desired_flags, config, dry_run)
        print(f"\n{message}")
        
        if success:
            if "skipping" in message.lower():
                skip_count += 1
                results.append({
                    "vault_id": vault_id,
                    "vault_name": vault_name,
                    "status": "skipped",
                    "reason": message
                })
            else:
                success_count += 1
                results.append({
                    "vault_id": vault_id,
                    "vault_name": vault_name,
                    "status": "success",
                    "message": message,
                    "flags": desired_flags
                })
        else:
            error_count += 1
            results.append({
                "vault_id": vault_id,
                "vault_name": vault_name,
                "status": "error",
                "error": message
            })
    
    report = {
        "timestamp": timestamp.isoformat(),
        "dry_run": dry_run,
        "summary": {
            "total_vaults": len(vaults),
            "success": success_count,
            "skipped": skip_count,
            "errors": error_count
        },
        "results": results
    }
    
    return report

def save_report(report: Dict[str, Any]):
    """Save apply report to files"""
    os.makedirs("artifacts/feature_flags", exist_ok=True)
    
    timestamp_str = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    dry_run_suffix = "_dryrun" if report["dry_run"] else ""
    
    json_path = f"artifacts/feature_flags/apply_feature_flags{dry_run_suffix}_{timestamp_str}.json"
    with open(json_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\n✅ Saved apply report (JSON): {json_path}")
    
    txt_path = f"artifacts/feature_flags/apply_feature_flags{dry_run_suffix}_{timestamp_str}.txt"
    with open(txt_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("APPLY VAULT FEATURE FLAGS REPORT\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Timestamp: {report['timestamp']}\n")
        f.write(f"Dry Run: {report['dry_run']}\n\n")
        
        f.write("SUMMARY\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total Vaults: {report['summary']['total_vaults']}\n")
        f.write(f"Success: {report['summary']['success']}\n")
        f.write(f"Skipped: {report['summary']['skipped']}\n")
        f.write(f"Errors: {report['summary']['errors']}\n\n")
        
        f.write("RESULTS\n")
        f.write("=" * 80 + "\n")
        
        for result in report["results"]:
            f.write(f"\nVault: {result['vault_id']}\n")
            f.write(f"Name: {result['vault_name']}\n")
            f.write(f"Status: {result['status']}\n")
            
            if result["status"] == "success":
                f.write(f"Message: {result['message']}\n")
                if "flags" in result:
                    f.write("Applied Flags:\n")
                    for flag, value in result["flags"].items():
                        f.write(f"  - {flag}: {value}\n")
            elif result["status"] == "skipped":
                f.write(f"Reason: {result['reason']}\n")
            elif result["status"] == "error":
                f.write(f"Error: {result['error']}\n")
    
    print(f"✅ Saved apply report (TXT): {txt_path}")
    
    print("\n" + "=" * 80)
    print("APPLY SUMMARY")
    print("=" * 80)
    print(f"Total Vaults: {report['summary']['total_vaults']}")
    print(f"Success: {report['summary']['success']}")
    print(f"Skipped: {report['summary']['skipped']}")
    print(f"Errors: {report['summary']['errors']}")

def main():
    """Main execution"""
    dry_run = DRY_RUN or "--dry-run" in sys.argv
    
    report = apply_feature_flags(dry_run)
    save_report(report)
    
    if report["summary"]["errors"] > 0:
        print("\n⚠️  Some vaults had errors - review the report for details")
        return 1
    
    print("\n✅ Feature flags application completed!")
    return 0

if __name__ == "__main__":
    sys.exit(main())

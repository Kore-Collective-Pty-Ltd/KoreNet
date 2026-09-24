#!/usr/bin/env python3
"""
Direct Database Vault Creation Script
Creates institutional, sovereign, and system vaults directly in PostgreSQL
NO MOCKS - Production mode only
"""

import subprocess
import json
import sys
from datetime import datetime, timezone
from typing import List, Dict, Any

PRODUCTION_MODE = True

class VaultCreator:
    def __init__(self):
        self.created_vaults = []
        self.failed_vaults = []
        
    def execute_sql(self, sql: str) -> tuple[bool, str]:
        """Execute SQL command via kubectl exec"""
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
    
    def create_vault(self, vault_config: Dict[str, Any]) -> bool:
        """Create a single vault in the database"""
        vault_id = vault_config['id']
        print(f"\n{'='*80}")
        print(f"Creating {vault_config['type_name']}: {vault_config['name']}")
        print(f"{'='*80}")
        
        sql = f"""
        INSERT INTO "Vaults" (
            "Id", "Balance", "EncryptedOwnerId", "VaultType", "IsPayLockXVault",
            "MultiSigThreshold", "AuthorizedSigners", "WeeklyLimit", "DailyLimit", "PerTxLimit",
            "CallableInsuranceBondId", "Jurisdiction", "RegulatoryComplianceLevel",
            "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency", "VaultName",
            "PairedWallets", "IssuedCards", "KoreId"
        ) VALUES (
            '{vault_id}',
            0.00,
            '{vault_config['owner']}',
            {vault_config['vault_type']},
            false,
            {vault_config['multisig_threshold']},
            '{vault_config['authorized_signers']}',
            {vault_config['weekly_limit']},
            {vault_config['daily_limit']},
            {vault_config['per_tx_limit']},
            '',
            {vault_config['jurisdiction']},
            '{vault_config['compliance_level']}',
            NOW(),
            NOW(),
            '{vault_config['audit_trail']}',
            false,
            '{vault_config['currency']}',
            '{vault_config['name']}',
            '',
            '',
            '{vault_config['kore_id']}'
        );
        """
        
        success, output = self.execute_sql(sql)
        
        if success:
            print(f"✅ Successfully created vault: {vault_id}")
            self.created_vaults.append({
                'id': vault_id,
                'name': vault_config['name'],
                'type': vault_config['type_name'],
                'currency': vault_config['currency']
            })
            return True
        else:
            print(f"❌ Failed to create vault: {vault_id}")
            print(f"Error: {output}")
            self.failed_vaults.append({
                'id': vault_id,
                'name': vault_config['name'],
                'type': vault_config['type_name'],
                'error': output
            })
            return False
    
    def generate_institutional_vaults(self) -> List[Dict[str, Any]]:
        """Generate 9 institutional vault configurations"""
        institutions = [
            {
                'name': 'Ghana Commercial Bank Institutional Vault',
                'id': 'GCB-INSTITUTIONAL-2256A109',
                'kore_id': 'GCBINSTITUTIONAL2256A109',
                'currency': 'USD',
                'compliance': 'GCB',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Standard Bank South Africa Institutional Vault',
                'id': 'SBSA-INSTITUTIONAL-3A7B2C4D',
                'kore_id': 'SBSAINSTITUTIONAL3A7B2C4D',
                'currency': 'ZAR',
                'compliance': 'SARB',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Emirates NBD Institutional Vault',
                'id': 'ENBD-INSTITUTIONAL-5E8F9A1B',
                'kore_id': 'ENBDINSTITUTIONAL5E8F9A1B',
                'currency': 'AED',
                'compliance': 'CBUAE',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Barclays UK Institutional Vault',
                'id': 'BARC-INSTITUTIONAL-7C2D4E6F',
                'kore_id': 'BARCINSTITUTIONAL7C2D4E6F',
                'currency': 'GBP',
                'compliance': 'FCA',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'JPMorgan Chase Institutional Vault',
                'id': 'JPMC-INSTITUTIONAL-9A4B6C8D',
                'kore_id': 'JPMCINSTITUTIONAL9A4B6C8D',
                'currency': 'USD',
                'compliance': 'FED',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Deutsche Bank Institutional Vault',
                'id': 'DB-INSTITUTIONAL-1B5C7D9E',
                'kore_id': 'DBINSTITUTIONAL1B5C7D9E',
                'currency': 'EUR',
                'compliance': 'BAFIN',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Access Bank Nigeria Institutional Vault',
                'id': 'ABN-INSTITUTIONAL-3C6D8E0F',
                'kore_id': 'ABNINSTITUTIONAL3C6D8E0F',
                'currency': 'NGN',
                'compliance': 'CBN',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'Kenya Commercial Bank Institutional Vault',
                'id': 'KCB-INSTITUTIONAL-5D7E9F1A',
                'kore_id': 'KCBINSTITUTIONAL5D7E9F1A',
                'currency': 'KES',
                'compliance': 'CBK',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            },
            {
                'name': 'National Bank of Egypt Institutional Vault',
                'id': 'NBE-INSTITUTIONAL-7E9F0A2B',
                'kore_id': 'NBEINSTITUTIONAL7E9F0A2B',
                'currency': 'EGP',
                'compliance': 'CBE',
                'weekly': 50000000000.00,
                'daily': 10000000000.00,
                'per_tx': 5000000000.00
            }
        ]
        
        vaults = []
        for inst in institutions:
            vaults.append({
                'id': inst['id'],
                'kore_id': inst['kore_id'],
                'name': inst['name'],
                'type_name': 'INSTITUTIONAL',
                'vault_type': 2,  # Institutional
                'owner': 'korenet-system',
                'multisig_threshold': 3,
                'authorized_signers': 'Bryan Maiden,General Benjii,System Admin',
                'weekly_limit': inst['weekly'],
                'daily_limit': inst['daily'],
                'per_tx_limit': inst['per_tx'],
                'jurisdiction': 'NULL',
                'compliance_level': inst['compliance'],
                'currency': inst['currency'],
                'audit_trail': f"Created via direct DB insert - {datetime.now(timezone.utc).isoformat()}"
            })
        
        return vaults
    
    def generate_sovereign_vaults(self) -> List[Dict[str, Any]]:
        """Generate 5 sovereign vault configurations"""
        sovereigns = [
            {
                'name': 'South African Reserve Bank Sovereign Vault',
                'id': 'SARB-SOVEREIGN-A1B2C3D4',
                'kore_id': 'SARBSOVEREIGNA1B2C3D4',
                'currency': 'ZAR',
                'compliance': 'SARB_SOVEREIGN',
                'jurisdiction': 0  # SARB
            },
            {
                'name': 'Bank of Ghana Sovereign Vault',
                'id': 'BOG-SOVEREIGN-E5F6G7H8',
                'kore_id': 'BOGSOVEREIGNE5F6G7H8',
                'currency': 'GHS',
                'compliance': 'BOG_SOVEREIGN',
                'jurisdiction': 'NULL'
            },
            {
                'name': 'Central Bank of UAE Sovereign Vault',
                'id': 'CBUAE-SOVEREIGN-I9J0K1L2',
                'kore_id': 'CBUAESOVEREIGNI9J0K1L2',
                'currency': 'AED',
                'compliance': 'CBUAE_SOVEREIGN',
                'jurisdiction': 'NULL'
            },
            {
                'name': 'Bank of England Sovereign Vault',
                'id': 'BOE-SOVEREIGN-M3N4O5P6',
                'kore_id': 'BOESOVEREIGNM3N4O5P6',
                'currency': 'GBP',
                'compliance': 'BOE_SOVEREIGN',
                'jurisdiction': 'NULL'
            },
            {
                'name': 'Federal Reserve Sovereign Vault',
                'id': 'FED-SOVEREIGN-Q7R8S9T0',
                'kore_id': 'FEDSOVEREIGNQ7R8S9T0',
                'currency': 'USD',
                'compliance': 'FED_SOVEREIGN',
                'jurisdiction': 'NULL'
            }
        ]
        
        vaults = []
        for sov in sovereigns:
            vaults.append({
                'id': sov['id'],
                'kore_id': sov['kore_id'],
                'name': sov['name'],
                'type_name': 'SOVEREIGN',
                'vault_type': 3,  # Sovereign
                'owner': 'korenet-system',
                'multisig_threshold': 4,
                'authorized_signers': 'Bryan Maiden,General Benjii,System Admin,Treasury Officer',
                'weekly_limit': 100000000000.00,
                'daily_limit': 20000000000.00,
                'per_tx_limit': 10000000000.00,
                'jurisdiction': sov['jurisdiction'],
                'compliance_level': sov['compliance'],
                'currency': sov['currency'],
                'audit_trail': f"Created via direct DB insert - {datetime.now(timezone.utc).isoformat()}"
            })
        
        return vaults
    
    def generate_system_vaults(self) -> List[Dict[str, Any]]:
        """Generate 4 system vault configurations (using PayLockX type like INFINITY_MASTER_VAULT)"""
        systems = [
            {
                'name': 'Settlement System Vault',
                'id': 'SETTLEMENT-SYSTEM-U1V2W3X4',
                'kore_id': 'SETTLEMENTSYSTEMU1V2W3X4',
                'currency': 'ZAR',
                'compliance': 'SYSTEM_SETTLEMENT'
            },
            {
                'name': 'Treasury System Vault',
                'id': 'TREASURY-SYSTEM-Y5Z6A7B8',
                'kore_id': 'TREASURYSYSTEMY5Z6A7B8',
                'currency': 'ZAR',
                'compliance': 'SYSTEM_TREASURY'
            },
            {
                'name': 'Compliance System Vault',
                'id': 'COMPLIANCE-SYSTEM-C9D0E1F2',
                'kore_id': 'COMPLIANCESYSTEMC9D0E1F2',
                'currency': 'ZAR',
                'compliance': 'SYSTEM_COMPLIANCE'
            },
            {
                'name': 'Escrow System Vault',
                'id': 'ESCROW-SYSTEM-G3H4I5J6',
                'kore_id': 'ESCROWSYSTEMG3H4I5J6',
                'currency': 'ZAR',
                'compliance': 'SYSTEM_ESCROW'
            }
        ]
        
        vaults = []
        for sys in systems:
            vaults.append({
                'id': sys['id'],
                'kore_id': sys['kore_id'],
                'name': sys['name'],
                'type_name': 'SYSTEM',
                'vault_type': 1,  # PayLockX (matching INFINITY_MASTER_VAULT)
                'owner': 'korenet-system',
                'multisig_threshold': 3,
                'authorized_signers': 'General Benjii,BW Maiden,System Admin',
                'weekly_limit': 100000000000.00,
                'daily_limit': 20000000000.00,
                'per_tx_limit': 5000000000.00,
                'jurisdiction': 'NULL',
                'compliance_level': sys['compliance'],
                'currency': sys['currency'],
                'audit_trail': f"Created via direct DB insert - {datetime.now(timezone.utc).isoformat()}"
            })
        
        return vaults
    
    def create_all_vaults(self):
        """Create all vaults"""
        print("\n" + "="*80)
        print("KORENET DIRECT DATABASE VAULT CREATION")
        print("="*80)
        print("Creating vaults directly in PostgreSQL database")
        print("NO MOCKS - Production mode only")
        print("="*80)
        
        all_vaults = []
        all_vaults.extend(self.generate_institutional_vaults())
        all_vaults.extend(self.generate_sovereign_vaults())
        all_vaults.extend(self.generate_system_vaults())
        
        print(f"\nTotal vaults to create: {len(all_vaults)}")
        print(f"  - Institutional: 9")
        print(f"  - Sovereign: 5")
        print(f"  - System: 4")
        
        for vault in all_vaults:
            self.create_vault(vault)
        
        print("\n" + "="*80)
        print("VAULT CREATION SUMMARY")
        print("="*80)
        print(f"✅ Successfully Created: {len(self.created_vaults)} vaults")
        print(f"❌ Failed: {len(self.failed_vaults)} vaults")
        
        if self.created_vaults:
            print("\n✅ CREATED VAULTS:")
            for vault in self.created_vaults:
                print(f"  - {vault['type']}: {vault['name']} ({vault['id']}) - {vault['currency']}")
        
        if self.failed_vaults:
            print("\n❌ FAILED VAULTS:")
            for vault in self.failed_vaults:
                print(f"  - {vault['type']}: {vault['name']} - {vault['error'][:100]}")
        
        report = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'total_vaults': len(all_vaults),
            'created': len(self.created_vaults),
            'failed': len(self.failed_vaults),
            'created_vaults': self.created_vaults,
            'failed_vaults': self.failed_vaults
        }
        
        with open('/home/ubuntu/repos/KoreNet/artifacts/direct_db_vault_creation_report.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📄 Report saved to: artifacts/direct_db_vault_creation_report.json")
        print("="*80)
        
        if len(self.failed_vaults) > 0:
            print(f"\n⚠️  {len(self.failed_vaults)} vaults failed to create")
            return 1
        else:
            print("\n✅ All vaults created successfully!")
            return 0

if __name__ == "__main__":
    if not PRODUCTION_MODE:
        print("ERROR: PRODUCTION_MODE must be True")
        sys.exit(1)
    
    creator = VaultCreator()
    sys.exit(creator.create_all_vaults())

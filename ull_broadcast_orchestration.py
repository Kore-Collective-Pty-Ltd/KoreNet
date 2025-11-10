#!/usr/bin/env python3
"""
ULL Broadcast and Ledger Sync Orchestration Script
Broadcast compliance status to ULL and sync ledgers for all vaults globally
NO MOCKS OR SIMULATIONS - Production mode only
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from korenet_auth import KoreNetAuth

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

try:
    import requests
except ImportError:
    print("❌ Required packages not installed. Please run: pip install -r requirements.txt")
    sys.exit(1)


class ULLBroadcastOrchestrationService:
    """Orchestrate ULL compliance broadcasts and ledger synchronization"""
    
    def __init__(self, api_base_url: str = "https://api.korenet.cloud", strict_production: bool = True):
        self.api_base_url = api_base_url
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.broadcast_results: List[Dict[str, Any]] = []
        self.timestamp = datetime.utcnow()
        
        self.target_systems = [
            "ULL-GLOBAL-NETWORK",
            "VALIDATOR-NETWORK",
            "COMPLIANCE-MONITORING",
            "REGULATORY-AUTHORITIES",
            "BANKING-PARTNERS",
            "CBDC-INTEGRATIONS",
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement"
        ]
        
        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")
    
    async def broadcast_vault_to_ull(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Broadcast vault compliance status to ULL and sync ledger"""
        vault_id = vault.get("vaultId", "")
        vault_type = vault.get("vaultType", "unknown")
        
        print(f"\n📡 Broadcasting vault to ULL: {vault_id} (type: {vault_type})")
        
        result = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "timestamp": datetime.utcnow().isoformat(),
            "broadcastId": None,
            "targetSystems": self.target_systems,
            "ledgerSyncStatus": None,
            "status": "pending",
            "errors": []
        }
        
        try:
            broadcast_response = await self._broadcast_compliance_status(vault_id)
            
            if broadcast_response:
                result["broadcastId"] = broadcast_response.get("broadcastId")
                result["status"] = "broadcast_sent"
                print(f"  ✅ ULL broadcast sent: {result['broadcastId']}")
            else:
                result["errors"].append("Failed to broadcast compliance status")
                result["status"] = "broadcast_failed"
                return result
            
            ledger_sync_response = await self._sync_vault_ledger(vault_id)
            
            if ledger_sync_response:
                result["ledgerSyncStatus"] = ledger_sync_response.get("status")
                result["status"] = "completed"
                print(f"  ✅ Ledger sync completed: {result['ledgerSyncStatus']}")
            else:
                result["errors"].append("Failed to sync vault ledger")
                result["status"] = "ledger_sync_failed"
            
        except Exception as e:
            print(f"  ❌ Error broadcasting vault: {e}")
            result["errors"].append(str(e))
            result["status"] = "error"
        
        return result
    
    async def _broadcast_compliance_status(self, vault_id: str) -> Optional[Dict[str, Any]]:
        """Broadcast compliance status to ULL"""
        try:
            headers = self.auth.get_auth_headers()
            
            broadcast_request = {
                "entityId": vault_id,
                "entityType": "vault",
                "targetSystems": self.target_systems,
                "complianceDataTypes": [
                    "KYC",
                    "AML",
                    "OFAC",
                    "biometrics",
                    "proof_of_reserves",
                    "transaction_monitoring",
                    "credit_ratings",
                    "insurance_bonds",
                    "beneficial_ownership",
                    "CIS_data",
                    "sovereignty_validation",
                    "regulatory_licenses",
                    "transaction_limits",
                    "audit_trails"
                ]
            }
            
            response = requests.post(
                f"{self.api_base_url}/api/ull/broadcast-compliance",
                headers=headers,
                json=broadcast_request,
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                print(f"  ⚠️  ULL broadcast endpoint not found - may need to be implemented")
                return None
            else:
                print(f"  ⚠️  ULL broadcast returned {response.status_code}: {response.text[:200]}")
                return None
                
        except Exception as e:
            print(f"  ❌ Error broadcasting compliance status: {e}")
            return None
    
    async def _sync_vault_ledger(self, vault_id: str) -> Optional[Dict[str, Any]]:
        """Sync vault ledger across all systems"""
        try:
            headers = self.auth.get_auth_headers()
            
            sync_request = {
                "vaultId": vault_id,
                "syncTargets": [
                    "master_ledger",
                    "distributed_ledger",
                    "compliance_ledger",
                    "audit_trail",
                    "blockchain_anchor"
                ],
                "fullSync": True,
                "verifyIntegrity": True
            }
            
            response = requests.post(
                f"{self.api_base_url}/api/ledger/sync-vault",
                headers=headers,
                json=sync_request,
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                print(f"  ⚠️  Ledger sync endpoint not found - may need to be implemented")
                return None
            else:
                print(f"  ⚠️  Ledger sync returned {response.status_code}: {response.text[:200]}")
                return None
                
        except Exception as e:
            print(f"  ❌ Error syncing vault ledger: {e}")
            return None
    
    async def broadcast_all_vaults(self, vaults: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Broadcast all vaults to ULL with parallel execution"""
        print(f"\n📡 Starting ULL broadcast for {len(vaults)} vaults...")
        
        max_concurrent = 10
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def bounded_broadcast(vault):
            async with semaphore:
                return await self.broadcast_vault_to_ull(vault)
        
        tasks = [bounded_broadcast(vault) for vault in vaults]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        self.broadcast_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.broadcast_results.append({
                    "vaultId": vaults[i].get("vaultId", "unknown"),
                    "status": "error",
                    "errors": [str(result)]
                })
            else:
                self.broadcast_results.append(result)
        
        return self.broadcast_results
    
    def generate_broadcast_report(self) -> Dict[str, Any]:
        """Generate comprehensive broadcast report"""
        total_vaults = len(self.broadcast_results)
        completed = sum(1 for r in self.broadcast_results if r["status"] == "completed")
        broadcast_sent = sum(1 for r in self.broadcast_results if r["status"] == "broadcast_sent")
        errors = sum(1 for r in self.broadcast_results if r["status"] == "error")
        
        report = {
            "timestamp": self.timestamp.isoformat(),
            "summary": {
                "total_vaults": total_vaults,
                "completed": completed,
                "broadcast_sent": broadcast_sent,
                "errors": errors,
                "target_systems": self.target_systems
            },
            "results": self.broadcast_results
        }
        
        return report
    
    def save_broadcast_report(self, output_dir: str = "artifacts/ull_broadcast"):
        """Save broadcast report to files"""
        os.makedirs(output_dir, exist_ok=True)
        
        report = self.generate_broadcast_report()
        
        json_path = f"{output_dir}/ull_broadcast_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, 'w') as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved broadcast report: {json_path}")
        
        txt_path = f"{output_dir}/ull_broadcast_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        with open(txt_path, 'w') as f:
            f.write("="*80 + "\n")
            f.write("KORENET ULL BROADCAST AND LEDGER SYNC REPORT\n")
            f.write("="*80 + "\n\n")
            f.write(f"Timestamp: {report['timestamp']}\n\n")
            
            f.write("SUMMARY\n")
            f.write("-"*80 + "\n")
            f.write(f"Total Vaults: {report['summary']['total_vaults']}\n")
            f.write(f"Completed: {report['summary']['completed']}\n")
            f.write(f"Broadcast Sent: {report['summary']['broadcast_sent']}\n")
            f.write(f"Errors: {report['summary']['errors']}\n\n")
            
            f.write("TARGET SYSTEMS\n")
            f.write("-"*80 + "\n")
            for system in report['summary']['target_systems']:
                f.write(f"  - {system}\n")
            f.write("\n")
            
            f.write("BROADCAST DETAILS\n")
            f.write("-"*80 + "\n")
            for result in report['results']:
                f.write(f"\nVault ID: {result['vaultId']}\n")
                f.write(f"Type: {result.get('vaultType', 'unknown')}\n")
                f.write(f"Status: {result['status']}\n")
                
                if result.get('broadcastId'):
                    f.write(f"Broadcast ID: {result['broadcastId']}\n")
                if result.get('ledgerSyncStatus'):
                    f.write(f"Ledger Sync: {result['ledgerSyncStatus']}\n")
                
                if result.get('errors'):
                    f.write(f"Errors:\n")
                    for error in result['errors']:
                        f.write(f"  - {error}\n")
        
        print(f"✅ Saved broadcast summary: {txt_path}")


async def main():
    """Main ULL broadcast workflow"""
    print("="*80)
    print("📡 KORENET ULL BROADCAST AND LEDGER SYNC ORCHESTRATION SERVICE")
    print("="*80)
    
    inventory_file = "artifacts/inventory/vault_inventory_latest.json"
    
    if not os.path.exists(inventory_file):
        print(f"\n❌ Inventory file not found: {inventory_file}")
        print("   Please run global_vault_inventory.py first to generate vault inventory")
        return 1
    
    with open(inventory_file, 'r') as f:
        inventory_data = json.load(f)
    
    vaults = inventory_data.get("vaults", [])
    
    if not vaults:
        print("\n⚠️  No vaults found in inventory")
        return 1
    
    print(f"\n📋 Loaded {len(vaults)} vaults from inventory")
    
    service = ULLBroadcastOrchestrationService()
    
    await service.broadcast_all_vaults(vaults)
    
    service.save_broadcast_report()
    
    print("\n✅ ULL broadcast and ledger sync completed!")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

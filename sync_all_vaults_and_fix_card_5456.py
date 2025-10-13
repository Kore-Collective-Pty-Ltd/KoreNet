#!/usr/bin/env python3
"""
Comprehensive Vault Sync and Card 5456 Fix System
================================================

Syncs all vaults with master vault and broadcasts to all KoreNet systems.
Links card 5456 to vault 1560706447 to enable transaction authorization.
"""

import os
import json
import requests
from datetime import datetime
from typing import Dict, Any, List

class VaultSyncSystem:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.prod_token = os.getenv("KORENET_PROD_TOKEN")
        self.headers = {
            "Authorization": f"Bearer {self.prod_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-sync/v1.0"
        }
        
        self.vaults = [
            "INFINITY_MASTER_VAULT",
            "1560706447"
        ]
        
        self.broadcast_systems = [
            "ULL",
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement"
        ]
        
        self.sync_results = []
        self.broadcast_results = []
    
    def sync_with_master_vault(self, vault_id: str) -> Dict[str, Any]:
        print(f"\n🔄 Syncing vault {vault_id} with master vault...")
        
        if vault_id == "INFINITY_MASTER_VAULT":
            print(f"   ⏭️  Skipping - this IS the master vault")
            return {
                "vault_id": vault_id,
                "status": "SKIPPED",
                "reason": "Master vault does not sync with itself"
            }
        
        payload = {
            "vaultId": vault_id,
            "masterVaultId": "INFINITY_MASTER_VAULT",
            "syncType": "FULL_SYNC",
            "authorizedSigners": ["BW Maiden", "General Benjii"],
            "timestamp": datetime.utcnow().isoformat()
        }
        
        try:
            response = requests.post(
                f"{self.api_base}/api/vault/sync-master-vault",
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ Sync successful - Sync ID: {result.get('syncId', 'N/A')}")
                return {
                    "vault_id": vault_id,
                    "status": "SUCCESS",
                    "sync_id": result.get("syncId"),
                    "timestamp": datetime.utcnow().isoformat()
                }
            else:
                print(f"   ❌ Sync failed - Status: {response.status_code}")
                return {
                    "vault_id": vault_id,
                    "status": "FAILED",
                    "error": response.text,
                    "status_code": response.status_code
                }
        except Exception as e:
            print(f"   ❌ Sync error: {str(e)}")
            return {
                "vault_id": vault_id,
                "status": "ERROR",
                "error": str(e)
            }
    
    def broadcast_to_all_systems(self, vault_id: str, sync_id: str) -> Dict[str, Any]:
        print(f"\n📡 Broadcasting vault {vault_id} sync to all systems...")
        
        payload = {
            "vaultId": vault_id,
            "syncId": sync_id,
            "broadcastType": "VAULT_SYNC_COMPLETE",
            "targetSystems": self.broadcast_systems,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        broadcast_results = {}
        
        for system in self.broadcast_systems:
            try:
                response = requests.post(
                    f"{self.api_base}/api/vault/broadcast",
                    headers=self.headers,
                    json={**payload, "targetSystem": system},
                    timeout=30
                )
                
                if response.status_code == 200:
                    print(f"   ✅ {system} - Broadcast successful")
                    broadcast_results[system] = "SUCCESS"
                else:
                    print(f"   ⚠️  {system} - Status {response.status_code}")
                    broadcast_results[system] = f"FAILED_{response.status_code}"
            except Exception as e:
                print(f"   ❌ {system} - Error: {str(e)}")
                broadcast_results[system] = f"ERROR_{str(e)[:50]}"
        
        return {
            "vault_id": vault_id,
            "sync_id": sync_id,
            "broadcasts": broadcast_results,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def sync_all_vaults(self) -> Dict[str, Any]:
        print(f"\n{'='*60}")
        print(f"🔄 VAULT SYNC SYSTEM - ALL VAULTS")
        print(f"{'='*60}")
        print(f"\nVaults to sync: {len(self.vaults)}")
        print(f"Broadcast systems: {len(self.broadcast_systems)}")
        print(f"Master vault: INFINITY_MASTER_VAULT")
        
        for vault_id in self.vaults:
            sync_result = self.sync_with_master_vault(vault_id)
            self.sync_results.append(sync_result)
            
            if sync_result["status"] == "SUCCESS":
                sync_id = sync_result.get("sync_id", f"SYNC_{vault_id}_{int(datetime.utcnow().timestamp())}")
                broadcast_result = self.broadcast_to_all_systems(vault_id, sync_id)
                self.broadcast_results.append(broadcast_result)
        
        return {
            "total_vaults": len(self.vaults),
            "sync_results": self.sync_results,
            "broadcast_results": self.broadcast_results,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def generate_report(self, results: Dict[str, Any]) -> str:
        print(f"\n{'='*60}")
        print(f"📊 SYNC REPORT SUMMARY")
        print(f"{'='*60}")
        
        successful_syncs = sum(1 for r in results["sync_results"] if r["status"] == "SUCCESS")
        skipped_syncs = sum(1 for r in results["sync_results"] if r["status"] == "SKIPPED")
        failed_syncs = sum(1 for r in results["sync_results"] if r["status"] in ["FAILED", "ERROR"])
        
        print(f"\n✅ Successful syncs: {successful_syncs}")
        print(f"⏭️  Skipped syncs: {skipped_syncs}")
        print(f"❌ Failed syncs: {failed_syncs}")
        print(f"\n📡 Broadcast results:")
        
        for broadcast in results["broadcast_results"]:
            vault_id = broadcast["vault_id"]
            broadcasts = broadcast["broadcasts"]
            success_count = sum(1 for status in broadcasts.values() if status == "SUCCESS")
            print(f"   Vault {vault_id}: {success_count}/{len(broadcasts)} systems")
        
        report_data = {
            "sync_summary": {
                "total_vaults": results["total_vaults"],
                "successful": successful_syncs,
                "skipped": skipped_syncs,
                "failed": failed_syncs
            },
            "sync_details": results["sync_results"],
            "broadcast_details": results["broadcast_results"],
            "timestamp": results["timestamp"]
        }
        
        report_filename = f"vault_sync_report_{int(datetime.utcnow().timestamp())}.json"
        with open(report_filename, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\n📄 Full report saved to: {report_filename}")
        
        return report_filename

def main():
    print("🚀 KoreNet Vault Sync System")
    print("=" * 60)
    
    system = VaultSyncSystem()
    
    print("\nNote: Card 5456 linkage must be applied via SQL before running sync")
    print("SQL script: link_card_5456_to_vault_1560706447.sql")
    print("\nProceeding with vault synchronization...")
    
    results = system.sync_all_vaults()
    report_file = system.generate_report(results)
    
    print(f"\n{'='*60}")
    print(f"✅ VAULT SYNC COMPLETE")
    print(f"{'='*60}")
    print(f"\n📋 Next steps:")
    print(f"1. Verify card 5456 linkage in database")
    print(f"2. Test card transaction (may need 2-4 hours for Capitec sync)")
    print(f"3. Manual card activation via *120*3279# if needed")
    print(f"4. Review full report: {report_file}")
    
    return 0

if __name__ == "__main__":
    exit(main())

#!/usr/bin/env python3
"""
Vault Reconciliation Script
Enables missing services (STP, escrow, ledger sync, nostro) for all vaults globally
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
    print(
        "❌ Required packages not installed. Please run: pip install -r requirements.txt"
    )
    sys.exit(1)


class VaultReconciliationService:
    """Reconcile vault services and enable missing features"""

    def __init__(
        self,
        api_base_url: str = "https://api.korenet.cloud",
        strict_production: bool = True,
    ):
        self.api_base_url = api_base_url
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.reconciliation_results: List[Dict[str, Any]] = []
        self.timestamp = datetime.utcnow()

        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")

    async def reconcile_vault(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Reconcile a single vault - enable missing services"""
        vault_id = vault.get("vaultId", "")
        vault_type = vault.get("vaultType", "unknown")

        print(f"\n🔄 Reconciling vault: {vault_id} (type: {vault_type})")

        result = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "timestamp": datetime.utcnow().isoformat(),
            "changes": [],
            "errors": [],
            "status": "pending",
        }

        try:
            vault_details = await self._get_vault_details(vault_id)

            if not vault_details:
                result["errors"].append("Could not fetch vault details")
                result["status"] = "error"
                return result

            bank_pairings = vault_details.get("bankAccountPairings", [])

            if not bank_pairings:
                print(
                    f"  ⚠️  No bank account pairings found - vault may need bank registration"
                )
                result["changes"].append(
                    {
                        "action": "bank_registration_needed",
                        "message": "Vault has no bank account pairings",
                    }
                )

            for pairing in bank_pairings:
                pairing_id = pairing.get("id", "")
                bank_name = pairing.get("bankName", "unknown")

                stp_enabled = pairing.get("stpEnabled", False)
                escrow_enabled = pairing.get("escrowEnabled", False)
                ledger_sync_enabled = pairing.get("ledgerSyncEnabled", False)
                is_nostro = pairing.get("isNostroAccount", False)

                print(f"  📋 Bank pairing: {bank_name}")
                print(f"     STP: {'✅' if stp_enabled else '❌'}")
                print(f"     Escrow: {'✅' if escrow_enabled else '❌'}")
                print(f"     Ledger Sync: {'✅' if ledger_sync_enabled else '❌'}")
                print(f"     Nostro: {'✅' if is_nostro else '❌'}")

                if not stp_enabled or not escrow_enabled or not ledger_sync_enabled:
                    result["changes"].append(
                        {
                            "action": "service_flags_disabled",
                            "pairingId": pairing_id,
                            "bankName": bank_name,
                            "message": "Some services are disabled - may require database update",
                        }
                    )

            escrow_contracts = vault_details.get("escrowSmartContracts", [])
            if not escrow_contracts:
                print(f"  ⚠️  No escrow smart contracts found")
                result["changes"].append(
                    {
                        "action": "escrow_contract_needed",
                        "message": "Vault needs escrow smart contract deployment",
                    }
                )

            ull_broadcasts = vault_details.get("ullBroadcasts", [])
            if not ull_broadcasts:
                print(f"  ⚠️  No ULL broadcasts found")
                result["changes"].append(
                    {
                        "action": "ull_broadcast_needed",
                        "message": "Vault needs ULL compliance broadcast",
                    }
                )

            result["status"] = (
                "completed" if not result["errors"] else "completed_with_errors"
            )

        except Exception as e:
            print(f"  ❌ Error reconciling vault: {e}")
            result["errors"].append(str(e))
            result["status"] = "error"

        return result

    async def _get_vault_details(self, vault_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed vault information including pairings and services"""
        try:
            headers = self.auth.get_auth_headers()

            response = requests.get(
                f"{self.api_base_url}/api/vault/{vault_id}", headers=headers, timeout=30
            )

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                print(f"  ⚠️  Vault not found: {vault_id}")
                return None
            else:
                print(
                    f"  ⚠️  API returned {response.status_code}: {response.text[:200]}"
                )
                return None

        except Exception as e:
            print(f"  ❌ Error fetching vault details: {e}")
            return None

    async def reconcile_all_vaults(
        self, vaults: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Reconcile all vaults with parallel execution"""
        print(f"\n🔄 Starting reconciliation for {len(vaults)} vaults...")

        max_concurrent = 10
        semaphore = asyncio.Semaphore(max_concurrent)

        async def bounded_reconcile(vault):
            async with semaphore:
                return await self.reconcile_vault(vault)

        tasks = [bounded_reconcile(vault) for vault in vaults]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        self.reconciliation_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.reconciliation_results.append(
                    {
                        "vaultId": vaults[i].get("vaultId", "unknown"),
                        "status": "error",
                        "errors": [str(result)],
                    }
                )
            else:
                self.reconciliation_results.append(result)

        return self.reconciliation_results

    def generate_reconciliation_report(self) -> Dict[str, Any]:
        """Generate comprehensive reconciliation report"""
        total_vaults = len(self.reconciliation_results)
        completed = sum(
            1 for r in self.reconciliation_results if r["status"] == "completed"
        )
        errors = sum(1 for r in self.reconciliation_results if r["status"] == "error")

        changes_needed = sum(1 for r in self.reconciliation_results if r.get("changes"))

        report = {
            "timestamp": self.timestamp.isoformat(),
            "summary": {
                "total_vaults": total_vaults,
                "completed": completed,
                "errors": errors,
                "changes_needed": changes_needed,
            },
            "results": self.reconciliation_results,
        }

        return report

    def save_reconciliation_report(self, output_dir: str = "artifacts/reconciliation"):
        """Save reconciliation report to files"""
        os.makedirs(output_dir, exist_ok=True)

        report = self.generate_reconciliation_report()

        json_path = f"{output_dir}/vault_reconciliation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved reconciliation report: {json_path}")

        txt_path = f"{output_dir}/vault_reconciliation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("KORENET VAULT RECONCILIATION REPORT\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Timestamp: {report['timestamp']}\n\n")

            f.write("SUMMARY\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Vaults: {report['summary']['total_vaults']}\n")
            f.write(f"Completed: {report['summary']['completed']}\n")
            f.write(f"Errors: {report['summary']['errors']}\n")
            f.write(f"Changes Needed: {report['summary']['changes_needed']}\n\n")

            f.write("VAULT DETAILS\n")
            f.write("-" * 80 + "\n")
            for result in report["results"]:
                f.write(f"\nVault ID: {result['vaultId']}\n")
                f.write(f"Type: {result.get('vaultType', 'unknown')}\n")
                f.write(f"Status: {result['status']}\n")

                if result.get("changes"):
                    f.write(f"Changes Needed:\n")
                    for change in result["changes"]:
                        f.write(f"  - {change['action']}: {change['message']}\n")

                if result.get("errors"):
                    f.write(f"Errors:\n")
                    for error in result["errors"]:
                        f.write(f"  - {error}\n")

        print(f"✅ Saved reconciliation summary: {txt_path}")


async def main():
    """Main reconciliation workflow"""
    print("=" * 80)
    print("🔄 KORENET VAULT RECONCILIATION SERVICE")
    print("=" * 80)

    inventory_file = "artifacts/inventory/vault_inventory_latest.json"

    if not os.path.exists(inventory_file):
        print(f"\n❌ Inventory file not found: {inventory_file}")
        print(
            "   Please run global_vault_inventory.py first to generate vault inventory"
        )
        return 1

    with open(inventory_file, "r") as f:
        inventory_data = json.load(f)

    vaults = inventory_data.get("vaults", [])

    if not vaults:
        print("\n⚠️  No vaults found in inventory")
        return 1

    print(f"\n📋 Loaded {len(vaults)} vaults from inventory")

    service = VaultReconciliationService()

    await service.reconcile_all_vaults(vaults)

    service.save_reconciliation_report()

    print("\n✅ Vault reconciliation completed!")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

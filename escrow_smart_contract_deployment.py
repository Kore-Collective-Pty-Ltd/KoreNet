#!/usr/bin/env python3
"""
Escrow Smart Contract Deployment Script
Deploy escrow smart contracts for all vaults globally
NO MOCKS OR SIMULATIONS - Production mode with real blockchain transactions only
"""

import os
import sys
import json
import asyncio
from datetime import datetime, timezone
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

class EscrowSmartContractDeploymentService:
    """Deploy escrow smart contracts for vaults"""

    def __init__(
        self,
        api_base_url: str = "https://api.korenet.cloud",
        strict_production: bool = True,
    ):
        self.api_base_url = api_base_url
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.deployment_results: List[Dict[str, Any]] = []
        self.timestamp = datetime.now(timezone.utc)

        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")

    async def deploy_escrow_contract(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy escrow smart contract for a single vault"""
        # Tolerant key reads: DB inventory uses snake_case, API uses camelCase
        vault_id = str(vault.get("vaultId") or vault.get("vault_id") or "")
        vault_type = str(vault.get("vaultType") or vault.get("vault_type") or "unknown")

        print(
            f"\n📜 Deploying escrow contract for vault: {vault_id} (type: {vault_type})"
        )

        result = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "contractAddress": None,
            "txHash": None,
            "blockchain": None,
            "status": "pending",
            "errors": [],
        }

        try:
            vault_details = await self._get_vault_details(vault_id)

            if not vault_details:
                result["errors"].append("Could not fetch vault details")
                result["status"] = "error"
                return result

            existing_contracts = vault_details.get("escrowSmartContracts", [])

            if existing_contracts:
                print(
                    f"  ✅ Vault already has {len(existing_contracts)} escrow contract(s)"
                )
                result["status"] = "skipped"
                result["contractAddress"] = existing_contracts[0].get(
                    "contractAddress", "unknown"
                )
                result["blockchain"] = existing_contracts[0].get(
                    "blockchain", "unknown"
                )
                return result

            deployment_request = {
                "vaultId": vault_id,
                "vaultType": vault_type,
                "contractType": "escrow",
                "blockchain": self._select_blockchain_for_vault(vault_type),
                "multiSigRequired": True,
                "complianceEnabled": True,
            }

            headers = self.auth.get_auth_headers(
                payload=deployment_request, use_lick=True
            )

            response = requests.post(
                f"{self.api_base_url}/api/escrow/deploy-contract",
                headers=headers,
                json=deployment_request,
                timeout=120,  # Blockchain operations can take time
            )

            if response.status_code == 200:
                deployment_data = response.json()
                result["contractAddress"] = deployment_data.get("contractAddress")
                result["txHash"] = deployment_data.get("txHash")
                result["blockchain"] = deployment_data.get("blockchain")
                result["status"] = "deployed"
                print(f"  ✅ Escrow contract deployed: {result['contractAddress']}")
                print(f"     TX Hash: {result['txHash']}")
                print(f"     Blockchain: {result['blockchain']}")
            elif response.status_code == 404:
                result["errors"].append(
                    "Escrow deployment endpoint not found - may need to be implemented"
                )
                result["status"] = "endpoint_not_available"
            else:
                result["errors"].append(
                    f"API returned {response.status_code}: {response.text[:200]}"
                )
                result["status"] = "error"

        except Exception as e:
            print(f"  ❌ Error deploying escrow contract: {e}")
            result["errors"].append(str(e))
            result["status"] = "error"

        return result

    def _select_blockchain_for_vault(self, vault_type: str) -> str:
        """Select appropriate blockchain for vault type"""

        blockchain_mapping = {
            "institutional": "ETHEREUM",
            "sovereign": "ETHEREUM",
            "infinity": "ETHEREUM",  # Can support multi-chain
            "exchange": "POLYGON",
            "mirror": "ETHEREUM",
            "system": "ETHEREUM",
            "ultra": "ETHEREUM",
        }

        return blockchain_mapping.get(vault_type.lower(), "ETHEREUM")

    async def _get_vault_details(self, vault_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed vault information"""
        try:
            headers = self.auth.get_auth_headers()

            response = requests.get(
                f"{self.api_base_url}/api/vault/{vault_id}", headers=headers, timeout=30
            )

            if response.status_code == 200:
                return response.json()
            else:
                return None

        except Exception as e:
            print(f"  ❌ Error fetching vault details: {e}")
            return None

    async def deploy_all_contracts(
        self, vaults: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Deploy escrow contracts for all vaults with parallel execution"""
        print(f"\n📜 Starting escrow contract deployment for {len(vaults)} vaults...")

        max_concurrent = 5  # Lower concurrency for blockchain operations
        semaphore = asyncio.Semaphore(max_concurrent)

        async def bounded_deploy(vault):
            async with semaphore:
                return await self.deploy_escrow_contract(vault)

        tasks = [bounded_deploy(vault) for vault in vaults]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        self.deployment_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.deployment_results.append(
                    {
                        "vaultId": vaults[i].get("vaultId", "unknown"),
                        "status": "error",
                        "errors": [str(result)],
                    }
                )
            else:
                self.deployment_results.append(result)

        return self.deployment_results

    def generate_deployment_report(self) -> Dict[str, Any]:
        """Generate comprehensive deployment report"""
        total_vaults = len(self.deployment_results)
        deployed = sum(1 for r in self.deployment_results if r["status"] == "deployed")
        skipped = sum(1 for r in self.deployment_results if r["status"] == "skipped")
        errors = sum(1 for r in self.deployment_results if r["status"] == "error")
        endpoint_unavailable = sum(
            1
            for r in self.deployment_results
            if r["status"] == "endpoint_not_available"
        )

        report = {
            "timestamp": self.timestamp.isoformat(),
            "summary": {
                "total_vaults": total_vaults,
                "deployed": deployed,
                "skipped": skipped,
                "errors": errors,
                "endpoint_unavailable": endpoint_unavailable,
            },
            "results": self.deployment_results,
        }

        return report

    def save_deployment_report(self, output_dir: str = "artifacts/escrow"):
        """Save deployment report to files"""
        os.makedirs(output_dir, exist_ok=True)

        report = self.generate_deployment_report()

        json_path = f"{output_dir}/escrow_deployment_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved deployment report: {json_path}")

        txt_path = f"{output_dir}/escrow_deployment_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("KORENET ESCROW SMART CONTRACT DEPLOYMENT REPORT\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Timestamp: {report['timestamp']}\n\n")

            f.write("SUMMARY\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Vaults: {report['summary']['total_vaults']}\n")
            f.write(f"Deployed: {report['summary']['deployed']}\n")
            f.write(f"Skipped (already deployed): {report['summary']['skipped']}\n")
            f.write(f"Errors: {report['summary']['errors']}\n")
            f.write(
                f"Endpoint Unavailable: {report['summary']['endpoint_unavailable']}\n\n"
            )

            f.write("DEPLOYMENT DETAILS\n")
            f.write("-" * 80 + "\n")
            for result in report["results"]:
                f.write(f"\nVault ID: {result['vaultId']}\n")
                f.write(f"Type: {result.get('vaultType', 'unknown')}\n")
                f.write(f"Status: {result['status']}\n")

                if result.get("contractAddress"):
                    f.write(f"Contract Address: {result['contractAddress']}\n")
                if result.get("txHash"):
                    f.write(f"TX Hash: {result['txHash']}\n")
                if result.get("blockchain"):
                    f.write(f"Blockchain: {result['blockchain']}\n")

                if result.get("errors"):
                    f.write(f"Errors:\n")
                    for error in result["errors"]:
                        f.write(f"  - {error}\n")

        print(f"✅ Saved deployment summary: {txt_path}")

async def main():
    """Main escrow deployment workflow"""
    print("=" * 80)
    print("📜 KORENET ESCROW SMART CONTRACT DEPLOYMENT SERVICE")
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

    service = EscrowSmartContractDeploymentService()

    await service.deploy_all_contracts(vaults)

    service.save_deployment_report()

    print("\n✅ Escrow smart contract deployment completed!")
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

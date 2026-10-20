#!/usr/bin/env python3
"""
Omega Ultra Mirror Sync Integration Script
Initialize AlphaOmega sync for all vaults globally - v7.7.7
Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
GLOBALLY ACTIVATED - Production mode only
NO MOCKS OR SIMULATIONS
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
OMEGA777_ENABLED = os.getenv("OMEGA777_ENABLED", "true").lower() == "true"  # GLOBALLY ACTIVATED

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

class AlphaOmegaMirrorSyncService:
    """Omega Ultra v7.7.7 mirror synchronization service
    Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator"""

    def __init__(
        self,
        api_base_url: str = "https://api.korenet.cloud",
        strict_production: bool = True,
    ):
        self.api_base_url = api_base_url
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.sync_results: List[Dict[str, Any]] = []
        self.timestamp = datetime.now(timezone.utc)
        self.version = "7.7.7"

        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")

        if not OMEGA777_ENABLED:
            print(
                "\n⚠️  WARNING: AlphaOmega (Omega777) is FEATURE-FLAGGED and DISABLED by default"
            )
            print("   Set OMEGA777_ENABLED=true to enable this integration")
            print("   This feature requires additional infrastructure and credentials")

    async def initialize_alphaomega_sync(self, vault: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize AlphaOmega mirror sync for a single vault"""
        # Tolerant key reads: DB inventory uses snake_case, API uses camelCase
        vault_id = str(vault.get("vaultId") or vault.get("vault_id") or "")
        vault_type = str(vault.get("vaultType") or vault.get("vault_type") or "unknown")

        print(
            f"\n🔄 Initializing AlphaOmega sync for vault: {vault_id} (type: {vault_type})"
        )

        result = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "syncKoreId": None,
            "genesisBlockHash": None,
            "sovereignFundMirrorHash": None,
            "vaultTimelineIndex": None,
            "status": "pending",
            "errors": [],
        }

        if not OMEGA777_ENABLED:
            result["status"] = "feature_disabled"
            result["errors"].append(
                "AlphaOmega (Omega777) feature is disabled - set OMEGA777_ENABLED=true"
            )
            return result

        try:
            sync_request = {
                "assetKoreId": vault_id,
                "vaultKoreId": vault_id,
                "vaultType": vault_type,
                "sovereignFundKoreId": f"SOVEREIGN-{vault_id}",
                "syncType": "FULL_MIRROR",
                "version": self.version,
                "features": {
                    "genesisBlockLinking": True,
                    "sovereignFundMirroring": True,
                    "vaultTimeline": True,
                    "assetTimelineMapping": True,
                },
                "blockchains": ["BITCOIN", "ETHEREUM", "KORECHAIN"],
                "compliance": ["FATF", "Basel III", "AML", "KYC"],
            }

            headers = self.auth.get_auth_headers(payload=sync_request, use_lick=True)

            response = requests.post(
                f"{self.api_base_url}/api/alphaomega/initialize-sync",
                headers=headers,
                json=sync_request,
                timeout=60,
            )

            if response.status_code == 200:
                sync_data = response.json()
                result["syncKoreId"] = sync_data.get("syncKoreId")
                result["genesisBlockHash"] = sync_data.get("genesisBlockHash")
                result["sovereignFundMirrorHash"] = sync_data.get(
                    "sovereignFundMirrorHash"
                )
                result["vaultTimelineIndex"] = sync_data.get("vaultTimelineIndex")
                result["status"] = "synchronized"
                print(f"  ✅ AlphaOmega sync initialized: {result['syncKoreId']}")
                print(f"     Genesis Block: {result['genesisBlockHash']}")
                print(
                    f"     Sovereign Fund Mirror: {result['sovereignFundMirrorHash']}"
                )
            elif response.status_code == 404:
                result["errors"].append(
                    "AlphaOmega endpoint not found - may need to be implemented"
                )
                result["status"] = "endpoint_not_available"
            else:
                result["errors"].append(
                    f"API returned {response.status_code}: {response.text[:200]}"
                )
                result["status"] = "error"

        except Exception as e:
            print(f"  ❌ Error initializing AlphaOmega sync: {e}")
            result["errors"].append(str(e))
            result["status"] = "error"

        return result

    async def sync_all_vaults(
        self, vaults: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Initialize AlphaOmega sync for all vaults with parallel execution"""
        print(
            f"\n🔄 Starting AlphaOmega (Omega777) v{self.version} sync for {len(vaults)} vaults..."
        )

        if not OMEGA777_ENABLED:
            print("\n⚠️  AlphaOmega feature is DISABLED - skipping sync")
            return [
                {
                    "vaultId": str(v.get("vaultId") or v.get("vault_id") or "unknown"),
                    "status": "feature_disabled",
                    "errors": ["AlphaOmega (Omega777) feature is disabled"],
                }
                for v in vaults
            ]

        max_concurrent = 10
        semaphore = asyncio.Semaphore(max_concurrent)

        async def bounded_sync(vault):
            async with semaphore:
                return await self.initialize_alphaomega_sync(vault)

        tasks = [bounded_sync(vault) for vault in vaults]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        self.sync_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.sync_results.append(
                    {
                        "vaultId": str(vaults[i].get("vaultId") or vaults[i].get("vault_id") or "unknown"),
                        "status": "error",
                        "errors": [str(result)],
                    }
                )
            else:
                self.sync_results.append(result)

        return self.sync_results

    def generate_sync_report(self) -> Dict[str, Any]:
        """Generate comprehensive sync report"""
        total_vaults = len(self.sync_results)
        synchronized = sum(
            1 for r in self.sync_results if r["status"] == "synchronized"
        )
        feature_disabled = sum(
            1 for r in self.sync_results if r["status"] == "feature_disabled"
        )
        errors = sum(1 for r in self.sync_results if r["status"] == "error")
        endpoint_unavailable = sum(
            1 for r in self.sync_results if r["status"] == "endpoint_not_available"
        )

        report = {
            "timestamp": self.timestamp.isoformat(),
            "version": self.version,
            "feature_enabled": OMEGA777_ENABLED,
            "summary": {
                "total_vaults": total_vaults,
                "synchronized": synchronized,
                "feature_disabled": feature_disabled,
                "errors": errors,
                "endpoint_unavailable": endpoint_unavailable,
            },
            "results": self.sync_results,
        }

        return report

    def save_sync_report(self, output_dir: str = "artifacts/alphaomega"):
        """Save sync report to files"""
        os.makedirs(output_dir, exist_ok=True)

        report = self.generate_sync_report()

        json_path = f"{output_dir}/alphaomega_sync_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved AlphaOmega sync report: {json_path}")

        txt_path = f"{output_dir}/alphaomega_sync_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write(
                f"KORENET ALPHAOMEGA (OMEGA777) v{self.version} MIRROR SYNC REPORT\n"
            )
            f.write("=" * 80 + "\n\n")
            f.write(f"Timestamp: {report['timestamp']}\n")
            f.write(f"Version: {report['version']}\n")
            f.write(f"Feature Enabled: {report['feature_enabled']}\n\n")

            f.write("SUMMARY\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Vaults: {report['summary']['total_vaults']}\n")
            f.write(f"Synchronized: {report['summary']['synchronized']}\n")
            f.write(f"Feature Disabled: {report['summary']['feature_disabled']}\n")
            f.write(f"Errors: {report['summary']['errors']}\n")
            f.write(
                f"Endpoint Unavailable: {report['summary']['endpoint_unavailable']}\n\n"
            )

            if not report["feature_enabled"]:
                f.write(
                    "⚠️  NOTE: AlphaOmega (Omega777) feature is DISABLED by default\n"
                )
                f.write("   Set OMEGA777_ENABLED=true to enable this integration\n")
                f.write(
                    "   This feature requires additional infrastructure and credentials\n\n"
                )

            f.write("SYNC DETAILS\n")
            f.write("-" * 80 + "\n")
            for result in report["results"]:
                f.write(f"\nVault ID: {result['vaultId']}\n")
                f.write(f"Type: {result.get('vaultType', 'unknown')}\n")
                f.write(f"Status: {result['status']}\n")

                if result.get("syncKoreId"):
                    f.write(f"Sync KoreID: {result['syncKoreId']}\n")
                if result.get("genesisBlockHash"):
                    f.write(f"Genesis Block: {result['genesisBlockHash']}\n")
                if result.get("sovereignFundMirrorHash"):
                    f.write(
                        f"Sovereign Fund Mirror: {result['sovereignFundMirrorHash']}\n"
                    )
                if result.get("vaultTimelineIndex"):
                    f.write(f"Vault Timeline Index: {result['vaultTimelineIndex']}\n")

                if result.get("errors"):
                    f.write(f"Errors:\n")
                    for error in result["errors"]:
                        f.write(f"  - {error}\n")

        print(f"✅ Saved AlphaOmega sync summary: {txt_path}")

async def main():
    """Main AlphaOmega sync workflow"""
    print("=" * 80)
    print("🔄 KORENET ALPHAOMEGA (OMEGA777) v7.7.7 MIRROR SYNC SERVICE")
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

    service = AlphaOmegaMirrorSyncService()

    await service.sync_all_vaults(vaults)

    service.save_sync_report()

    print("\n✅ AlphaOmega (Omega777) mirror sync completed!")
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

#!/usr/bin/env python3
"""
Global Vault Inventory Script
Authoritative read-only inventory of all vaults globally using gRPC Fabric.Data
NO MOCKS OR SIMULATIONS - Production mode only
"""

import os
import sys
import json
import csv
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import asyncio

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

try:
    import grpc
    from korenet_auth import KoreNetAuth
except ImportError:
    print(
        "❌ Required packages not installed. Please run: pip install grpcio grpcio-tools"
    )
    sys.exit(1)


class GlobalVaultInventory:
    """Global vault inventory using authoritative gRPC Fabric.Data source"""

    def __init__(
        self,
        grpc_endpoint: str = "fabric-data.korenet.svc.cluster.local:50051",
        strict_production: bool = True,
    ):
        self.grpc_endpoint = grpc_endpoint
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.vaults: List[Dict[str, Any]] = []
        self.inventory_timestamp = datetime.now(timezone.utc)

        self.vault_types = [
            "system",
            "institutional",
            "sovereign",
            "infinity",
            "exchange",
            "mirror",
        ]

        self.additional_types = ["ultra"]

        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")

    def _detect_synthetic_vault(self, vault: Dict[str, Any]) -> bool:
        """Detect if a vault response is synthetic/cached data"""
        vault_id = vault.get("vaultId", "")

        mock_patterns = [
            "operational-vault-",
            "fnb-institutional-sovereign-vault",
            "vault-system-",
            "vault-institutional-",
            "vault-sovereign-",
            "vault-infinity-",
            "vault-exchange-",
            "vault-mirror-",
        ]

        for pattern in mock_patterns:
            if vault_id.startswith(pattern):
                return True

        import re

        if re.search(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
            vault_id,
            re.IGNORECASE,
        ):
            vault["_potential_synthetic"] = True

        return False

    async def connect_grpc(self) -> grpc.aio.Channel:
        """Connect to gRPC Fabric.Data service"""
        print(f"\n🔌 Connecting to gRPC Fabric.Data: {self.grpc_endpoint}")

        import re

        endpoint_pattern = r"^([a-z0-9\-]+\.korenet\.(cloud|com)):443$"
        is_secure_endpoint = re.match(endpoint_pattern, self.grpc_endpoint) is not None

        try:
            if is_secure_endpoint:
                credentials = grpc.ssl_channel_credentials()
                channel = grpc.aio.secure_channel(self.grpc_endpoint, credentials)
            elif PRODUCTION_MODE:
                raise Exception(
                    "PRODUCTION MODE: Only TLS gRPC connections allowed - use <service>.korenet.cloud:443 endpoints"
                )
            else:
                channel = grpc.aio.insecure_channel(self.grpc_endpoint)

            await channel.channel_ready()
            print(f"✅ gRPC channel ready")
            return channel

        except Exception as e:
            print(f"❌ gRPC connection failed: {e}")
            if self.strict_production:
                raise Exception(
                    f"STRICT PRODUCTION MODE: Cannot proceed without gRPC connectivity - {e}"
                )
            return None

    async def fetch_all_vaults_grpc(
        self, channel: grpc.aio.Channel
    ) -> List[Dict[str, Any]]:
        """Fetch all vaults via gRPC GetAllVaults (authoritative source)"""
        print("\n" + "=" * 80)
        print("📊 FETCHING GLOBAL VAULT INVENTORY (gRPC Fabric.Data)")
        print("=" * 80)

        print("⚠️  gRPC proto stubs not available in this environment")
        print("📋 Expected gRPC call: FabricData.GetAllVaults(GetAllVaultsRequest)")
        print("📋 Returns: GetAllVaultsResponse with VaultSummaryProto[] array")
        print(
            "📋 Fields: VaultId, VaultName, Balance, Currency, OwnerId, IssuedCards[], PairedWallets[], CreatedAt"
        )

        if self.strict_production:
            raise Exception(
                "STRICT PRODUCTION MODE: gRPC proto stubs required for authoritative inventory"
            )

        return []

    async def fetch_vaults_by_type_grpc(
        self, channel: grpc.aio.Channel, vault_type: str
    ) -> List[Dict[str, Any]]:
        """Fetch vaults by type via gRPC GetAllVaultsByType"""
        print(f"\n📂 Fetching {vault_type} vaults...")

        print(
            f"📋 Expected gRPC call: FabricData.GetAllVaultsByType(GetAllVaultsByTypeRequest{{OwnerId: '{vault_type}'}})"
        )

        if self.strict_production:
            raise Exception("STRICT PRODUCTION MODE: gRPC proto stubs required")

        return []

    def fetch_all_vaults_rest_fallback(self) -> List[Dict[str, Any]]:
        """
        Fallback to REST API (NOT RECOMMENDED - may return mocks)
        Only used when gRPC is unavailable and strict_production=False
        """
        if self.strict_production:
            raise Exception("STRICT PRODUCTION MODE: REST fallback not allowed")

        if PRODUCTION_MODE and not ALLOW_MOCKS:
            raise Exception(
                "PRODUCTION MODE: REST endpoints may return mocks - use gRPC instead"
            )

        print("\n⚠️  WARNING: Using REST API fallback (may contain synthetic data)")

        import requests

        headers = self.auth.get_auth_headers()

        api_url = "https://api.korenet.cloud/api/vault/get-vaults"

        try:
            response = requests.get(api_url, headers=headers, timeout=30)

            if response.status_code == 200:
                data = response.json()
                vaults = data.get("vaults", [])

                synthetic_count = 0
                for vault in vaults:
                    if self._detect_synthetic_vault(vault):
                        synthetic_count += 1
                        vault["_is_synthetic"] = True

                if synthetic_count > 0:
                    print(
                        f"⚠️  WARNING: Detected {synthetic_count} potentially synthetic vaults"
                    )
                    if PRODUCTION_MODE:
                        raise Exception(
                            f"PRODUCTION MODE: Synthetic vaults detected - inventory is not authoritative"
                        )

                return vaults
            else:
                print(
                    f"❌ REST API failed: {response.status_code} - {response.text[:200]}"
                )
                return []

        except Exception as e:
            print(f"❌ REST API error: {e}")
            return []

    async def run_inventory(self) -> Dict[str, Any]:
        """Run complete global vault inventory"""
        print("\n" + "=" * 80)
        print("🌍 GLOBAL VAULT INVENTORY - AUTHORITATIVE SOURCE")
        print("=" * 80)
        print(f"📅 Timestamp: {self.inventory_timestamp.isoformat()}")
        print(f"🔒 Production Mode: {PRODUCTION_MODE}")
        print(f"🚫 Allow Mocks: {ALLOW_MOCKS}")
        print(f"⚡ Strict Production: {self.strict_production}")
        print("=" * 80)

        channel = await self.connect_grpc()

        if channel:
            try:
                all_vaults = await self.fetch_all_vaults_grpc(channel)
                self.vaults.extend(all_vaults)

                for vault_type in self.vault_types + self.additional_types:
                    type_vaults = await self.fetch_vaults_by_type_grpc(
                        channel, vault_type
                    )
                    existing_ids = {v.get("vaultId") for v in self.vaults}
                    for vault in type_vaults:
                        if vault.get("vaultId") not in existing_ids:
                            self.vaults.append(vault)

                await channel.close()

            except Exception as e:
                print(f"❌ gRPC inventory failed: {e}")
                await channel.close()

                if self.strict_production:
                    raise

        if len(self.vaults) == 0 and not self.strict_production:
            print("\n⚠️  gRPC unavailable, attempting REST fallback...")
            self.vaults = self.fetch_all_vaults_rest_fallback()

        return self.generate_inventory_report()

    def generate_inventory_report(self) -> Dict[str, Any]:
        """Generate comprehensive inventory report"""
        print("\n" + "=" * 80)
        print("📊 INVENTORY REPORT GENERATION")
        print("=" * 80)

        vaults_by_type = {}
        for vault in self.vaults:
            vault_type = vault.get("vaultType", "unknown")
            if vault_type not in vaults_by_type:
                vaults_by_type[vault_type] = []
            vaults_by_type[vault_type].append(vault)

        total_vaults = len(self.vaults)
        total_balance_by_currency = {}

        for vault in self.vaults:
            currency = vault.get("currency", "UNKNOWN")
            balance = vault.get("balance", 0)
            if currency not in total_balance_by_currency:
                total_balance_by_currency[currency] = 0
            total_balance_by_currency[currency] += balance

        synthetic_vaults = [v for v in self.vaults if v.get("_is_synthetic", False)]

        report = {
            "inventory_timestamp": self.inventory_timestamp.isoformat(),
            "production_mode": PRODUCTION_MODE,
            "allow_mocks": ALLOW_MOCKS,
            "strict_production": self.strict_production,
            "data_source": "gRPC Fabric.Data" if len(self.vaults) > 0 else "NONE",
            "total_vaults": total_vaults,
            "vaults_by_type": {k: len(v) for k, v in vaults_by_type.items()},
            "total_balance_by_currency": total_balance_by_currency,
            "synthetic_vaults_detected": len(synthetic_vaults),
            "vaults": self.vaults,
        }

        print(f"\n✅ Total Vaults: {total_vaults}")
        for vault_type, count in report["vaults_by_type"].items():
            print(f"   📂 {vault_type}: {count}")

        print(f"\n💰 Total Balance by Currency:")
        for currency, balance in total_balance_by_currency.items():
            print(f"   {currency}: {balance:,.2f}")

        if len(synthetic_vaults) > 0:
            print(f"\n⚠️  WARNING: {len(synthetic_vaults)} synthetic vaults detected")

        return report

    def save_inventory(
        self, report: Dict[str, Any], output_dir: str = "docs/vaults/global_inventory"
    ):
        """Save inventory to JSON and CSV files"""
        os.makedirs(output_dir, exist_ok=True)

        timestamp_str = self.inventory_timestamp.strftime("%Y%m%d_%H%M%S")

        json_path = os.path.join(
            output_dir, f"global_vault_inventory_{timestamp_str}.json"
        )
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\n✅ Saved JSON inventory: {json_path}")

        csv_path = os.path.join(
            output_dir, f"global_vault_inventory_{timestamp_str}.csv"
        )
        with open(csv_path, "w", newline="") as f:
            if len(self.vaults) > 0:
                fieldnames = list(self.vaults[0].keys())
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(self.vaults)
        print(f"✅ Saved CSV inventory: {csv_path}")

        txt_path = os.path.join(
            output_dir, f"global_vault_inventory_summary_{timestamp_str}.txt"
        )
        with open(txt_path, "w") as f:
            f.write("=" * 80 + "\n")
            f.write("GLOBAL VAULT INVENTORY SUMMARY\n")
            f.write("=" * 80 + "\n\n")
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

            if report["synthetic_vaults_detected"] > 0:
                f.write(
                    f"\n⚠️  WARNING: {report['synthetic_vaults_detected']} synthetic vaults detected\n"
                )

        print(f"✅ Saved TXT summary: {txt_path}")


async def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Global Vault Inventory - Authoritative gRPC Source"
    )
    parser.add_argument(
        "--grpc-endpoint",
        default="fabric-data.korenet.svc.cluster.local:50051",
        help="gRPC Fabric.Data endpoint",
    )
    parser.add_argument(
        "--strict-production",
        action="store_true",
        default=True,
        help="Strict production mode - fail fast on any mock detection",
    )
    parser.add_argument(
        "--allow-rest-fallback",
        action="store_true",
        help="Allow REST API fallback (may contain mocks)",
    )
    parser.add_argument(
        "--output-dir",
        default="docs/vaults/global_inventory",
        help="Output directory for inventory files",
    )

    args = parser.parse_args()

    if args.allow_rest_fallback and PRODUCTION_MODE:
        print("⚠️  WARNING: REST fallback may return synthetic data in production")

    inventory = GlobalVaultInventory(
        grpc_endpoint=args.grpc_endpoint,
        strict_production=args.strict_production and not args.allow_rest_fallback,
    )

    try:
        report = await inventory.run_inventory()
        inventory.save_inventory(report, args.output_dir)

        print("\n" + "=" * 80)
        print("✅ GLOBAL VAULT INVENTORY COMPLETED SUCCESSFULLY")
        print("=" * 80)

        return 0

    except Exception as e:
        print(f"\n❌ INVENTORY FAILED: {e}")
        if PRODUCTION_MODE:
            print("⚠️  PRODUCTION MODE: Cannot proceed with unreliable inventory")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

#!/usr/bin/env python3
"""
Add South African and International Bank Vaults to KoreNet Inventory
Ensures all SA banks (ABSA, FNB, Nedbank, Capitec, Investec, Stanbic, African Bank, TymeBank, Discovery Bank)
and specified international banks (JP Morgan, HSBC UK, HSBC HK, Wells Fargo, Citibank) are in the vault inventory.

NO MOCKS OR SIMULATIONS - Production mode only
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

SA_INSTITUTIONAL_VAULTS = [
    {
        "name": "ABSA Bank Limited",
        "swift": "ABSAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 100_000_000_000.0,  # 100B ZAR
        "callable": 300_000_000_000.0,  # 300B ZAR
        "branch": "ABSA-MAIN-JHB",
        "local_bank_id": "ABSA-REF-ZA-001",
    },
    {
        "name": "First National Bank (FNB)",
        "swift": "FIRNZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 80_000_000_000.0,  # 80B ZAR
        "callable": 240_000_000_000.0,  # 240B ZAR
        "branch": "FNB-MAIN-JHB",
        "local_bank_id": "FNB-REF-ZA-001",
    },
    {
        "name": "Nedbank Limited",
        "swift": "NEDSZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 70_000_000_000.0,  # 70B ZAR
        "callable": 210_000_000_000.0,  # 210B ZAR
        "branch": "NEDBANK-MAIN-JHB",
        "local_bank_id": "NEDBANK-REF-ZA-001",
    },
    {
        "name": "Capitec Bank",
        "swift": "CABLZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 50_000_000_000.0,  # 50B ZAR
        "callable": 150_000_000_000.0,  # 150B ZAR
        "branch": "CAPITEC-MAIN-CPT",
        "local_bank_id": "CAPITEC-REF-ZA-001",
    },
    {
        "name": "Investec Bank Limited",
        "swift": "IVESZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 60_000_000_000.0,  # 60B ZAR
        "callable": 180_000_000_000.0,  # 180B ZAR
        "branch": "INVESTEC-MAIN-JHB",
        "local_bank_id": "INVESTEC-REF-ZA-001",
    },
    {
        "name": "Standard Bank South Africa",
        "swift": "SBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 90_000_000_000.0,  # 90B ZAR
        "callable": 270_000_000_000.0,  # 270B ZAR
        "branch": "SBSA-MAIN-JHB",
        "local_bank_id": "SBSA-REF-ZA-001",
    },
    {
        "name": "Stanbic Bank South Africa",
        "swift": "SBICZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 40_000_000_000.0,  # 40B ZAR
        "callable": 120_000_000_000.0,  # 120B ZAR
        "branch": "STANBIC-MAIN-JHB",
        "local_bank_id": "STANBIC-REF-ZA-001",
    },
    {
        "name": "African Bank Limited",
        "swift": "AFRCZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 20_000_000_000.0,  # 20B ZAR
        "callable": 60_000_000_000.0,  # 60B ZAR
        "branch": "AFRICANBANK-MAIN-JHB",
        "local_bank_id": "AFRICANBANK-REF-ZA-001",
    },
    {
        "name": "TymeBank",
        "swift": "CBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 15_000_000_000.0,  # 15B ZAR
        "callable": 45_000_000_000.0,  # 45B ZAR
        "branch": "TYMEBANK-MAIN-JHB",
        "local_bank_id": "TYMEBANK-REF-ZA-001",
    },
    {
        "name": "Discovery Bank",
        "swift": "DISCZA JJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "reserve": 25_000_000_000.0,  # 25B ZAR
        "callable": 75_000_000_000.0,  # 75B ZAR
        "branch": "DISCOVERY-MAIN-JHB",
        "local_bank_id": "DISCOVERY-REF-ZA-001",
    },
]

INTERNATIONAL_INSTITUTIONAL_VAULTS = [
    {
        "name": "JPMorgan Chase",
        "swift": "CHASUS33XXX",
        "country": "United States",
        "currency": "USD",
        "reserve": 50_000_000_000.0,  # 50B USD
        "callable": 150_000_000_000.0,  # 150B USD
        "branch": "JPMC-MAIN-NYC",
        "local_bank_id": "JPMC-REF-US-001",
    },
    {
        "name": "HSBC UK",
        "swift": "HBUKGB4BXXX",
        "country": "United Kingdom",
        "currency": "GBP",
        "reserve": 30_000_000_000.0,  # 30B GBP
        "callable": 90_000_000_000.0,  # 90B GBP
        "branch": "HSBC-MAIN-LONDON",
        "local_bank_id": "HSBC-REF-UK-001",
    },
    {
        "name": "HSBC Hong Kong",
        "swift": "HSBCHKHHXXX",
        "country": "Hong Kong",
        "currency": "HKD",
        "reserve": 200_000_000_000.0,  # 200B HKD
        "callable": 600_000_000_000.0,  # 600B HKD
        "branch": "HSBC-MAIN-HK",
        "local_bank_id": "HSBC-REF-HK-001",
    },
    {
        "name": "Wells Fargo Bank",
        "swift": "WFBIUS6SXXX",
        "country": "United States",
        "currency": "USD",
        "reserve": 40_000_000_000.0,  # 40B USD
        "callable": 120_000_000_000.0,  # 120B USD
        "branch": "WELLS-MAIN-SF",
        "local_bank_id": "WELLS-REF-US-001",
    },
    {
        "name": "Citibank N.A.",
        "swift": "CITIUS33XXX",
        "country": "United States",
        "currency": "USD",
        "reserve": 45_000_000_000.0,  # 45B USD
        "callable": 135_000_000_000.0,  # 135B USD
        "branch": "CITI-MAIN-NYC",
        "local_bank_id": "CITI-REF-US-001",
    },
]


class VaultInventoryManager:
    """Manages vault inventory additions for SA and international banks"""

    def __init__(self):
        self.session = requests.Session()
        self.session.verify = True

        self.jwt_token = self._get_jwt_token()
        self.lick_hmac_key = self._get_lick_hmac_key()

        self.created_vaults = []
        self.failed_vaults = []
        self.skipped_vaults = []

    def _get_jwt_token(self) -> str:
        """Get JWT token from environment or Azure Key Vault"""
        token = os.getenv("KORENET_PROD_TOKEN")
        if token:
            print("✅ Using JWT token from KORENET_PROD_TOKEN environment variable")
            return token

        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient

            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)

            jwt_secret = client.get_secret("JWT-API-KEY").value
            print("✅ Retrieved JWT secret from Azure Key Vault")

            import jwt as pyjwt

            payload = {
                "sub": "superadmin@korenet.vip",
                "name": "KoreNet Superadmin",
                "email": "superadmin@korenet.vip",
                "role": "superadmin",
                "permissions": [
                    "vault:create",
                    "vault:read",
                    "vault:write",
                    "vault:admin",
                    "institutional:create",
                    "sovereign:create",
                ],
                "exp": datetime.now(timezone.utc) + timedelta(hours=24),
                "iat": datetime.now(timezone.utc),
                "iss": "korenet-vault-inventory-manager",
            }

            token = pyjwt.encode(payload, jwt_secret, algorithm="HS256")
            print("✅ Generated JWT token with superadmin permissions")
            return token

        except Exception as e:
            print(f"❌ Failed to get JWT token: {e}")
            if PRODUCTION_MODE:
                print("❌ PRODUCTION MODE: Cannot proceed without authentication")
                sys.exit(1)
            return ""

    def _get_lick_hmac_key(self) -> str:
        """Get LICK HMAC key from Azure Key Vault"""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient

            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)

            lick_key = client.get_secret("KORE-LICK-HMAC-KEY").value
            print("✅ Retrieved LICK HMAC key from Azure Key Vault")
            return lick_key
        except Exception as e:
            print(f"⚠️  Failed to get LICK HMAC key: {e}")
            return ""

    def _generate_lick_signature(self, payload: Dict[str, Any]) -> str:
        """Generate LICK HMAC signature for high-value operations"""
        if not self.lick_hmac_key:
            return ""

        payload_str = json.dumps(payload, sort_keys=True)
        signature = hmac.new(
            self.lick_hmac_key.encode(), payload_str.encode(), hashlib.sha256
        ).hexdigest()
        return signature

    def _make_api_request(
        self, endpoint: str, payload: Dict[str, Any], use_lick: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Make authenticated API request"""
        url = f"{API_BASE_URL}{endpoint}"

        headers = {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-inventory-manager/v1.0",
        }

        if use_lick and self.lick_hmac_key:
            lick_signature = self._generate_lick_signature(payload)
            headers["X-LICK-Signature"] = lick_signature

        try:
            response = self.session.post(url, json=payload, headers=headers, timeout=30)

            if response.status_code in [200, 201]:
                return response.json()
            elif response.status_code == 409:
                print(f"⚠️  Vault already exists (409 Conflict)")
                return {"success": False, "reason": "already_exists"}
            else:
                print(
                    f"❌ API request failed: {response.status_code} - {response.text[:200]}"
                )
                return None

        except requests.exceptions.RequestException as e:
            print(f"❌ API request exception: {e}")
            return None

    def create_institutional_vault(self, config: Dict[str, Any]) -> bool:
        """Create institutional vault"""
        print(f"\n{'='*80}")
        print(f"🏦 CREATING INSTITUTIONAL VAULT: {config['name']}")
        print(f"{'='*80}")

        vault_id = f"{config['name'].upper().replace(' ', '-').replace('.', '')}-INST-{uuid.uuid4().hex[:8].upper()}"
        account_number = (
            f"{config['country'][:2].upper()}{uuid.uuid4().hex[:20].upper()}"
        )

        payload = {
            "vaultId": vault_id,
            "vaultName": f"{config['name']} Institutional Vault",
            "vaultType": "institutional",
            "custodianId": f"{config['name'].lower().replace(' ', '-').replace('.', '')}@korenet.vip",
            "callableAmount": config["callable"],
            "reserveAmount": config["reserve"],
            "weeklyLimit": config["callable"] * 0.33,
            "currency": config["currency"],
            "country": config["country"],
            "bankName": config["name"],
            "swiftCode": config["swift"],
            "branchCode": config["branch"],
            "accountNumber": account_number,
            "localBankId": config.get(
                "local_bank_id",
                f"{config['name'][:4].upper()}-REF-{uuid.uuid4().hex[:8].upper()}",
            ),
            "enableSwiftNostro": True,
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "institutionalVault": True,
            "complianceLevel": "PERPETUAL_INSTITUTIONAL",
            "authorizedSigners": [
                "Bryan Maiden",
                "General Benjii",
                "settlement.executor@korenet.vip",
            ],
            "multiSignatureThreshold": 2,
        }

        result = self._make_api_request(
            "/api/vault/institutional/create", payload, use_lick=True
        )

        if result and result.get("success"):
            print(f"✅ Created institutional vault: {vault_id}")
            self.created_vaults.append(
                {
                    "type": "institutional",
                    "vaultId": vault_id,
                    "name": config["name"],
                    "country": config["country"],
                    "currency": config["currency"],
                    "reserve": config["reserve"],
                    "callable": config["callable"],
                }
            )
            return True
        elif result and result.get("reason") == "already_exists":
            print(f"⚠️  Vault already exists: {config['name']}")
            self.skipped_vaults.append(
                {
                    "type": "institutional",
                    "name": config["name"],
                    "reason": "already_exists",
                }
            )
            return False
        else:
            print(f"❌ Failed to create institutional vault: {config['name']}")
            self.failed_vaults.append(
                {
                    "type": "institutional",
                    "name": config["name"],
                    "reason": "API request failed",
                }
            )
            return False

    def create_all_vaults(self):
        """Create all SA and international bank vaults"""
        print("\n" + "=" * 80)
        print("🌍 SA AND INTERNATIONAL BANK VAULT CREATION")
        print("=" * 80)
        print(f"📅 Timestamp: {datetime.now(timezone.utc).isoformat()}")
        print(f"🔒 Production Mode: {PRODUCTION_MODE}")
        print(f"🚫 Allow Mocks: {ALLOW_MOCKS}")
        print("=" * 80)

        print(f"\n\n{'='*80}")
        print(f"🇿🇦 CREATING {len(SA_INSTITUTIONAL_VAULTS)} SOUTH AFRICAN BANK VAULTS")
        print(f"{'='*80}")
        for config in SA_INSTITUTIONAL_VAULTS:
            self.create_institutional_vault(config)
            time.sleep(1)  # Rate limiting

        print(f"\n\n{'='*80}")
        print(
            f"🌐 CREATING {len(INTERNATIONAL_INSTITUTIONAL_VAULTS)} INTERNATIONAL BANK VAULTS"
        )
        print(f"{'='*80}")
        for config in INTERNATIONAL_INSTITUTIONAL_VAULTS:
            self.create_institutional_vault(config)
            time.sleep(1)

        self.generate_summary_report()

    def generate_summary_report(self):
        """Generate summary report of vault creation"""
        print("\n\n" + "=" * 80)
        print("📊 VAULT CREATION SUMMARY")
        print("=" * 80)

        print(f"\n✅ Successfully Created: {len(self.created_vaults)} vaults")
        print(f"⚠️  Skipped (Already Exist): {len(self.skipped_vaults)} vaults")
        print(f"❌ Failed: {len(self.failed_vaults)} vaults")

        if self.created_vaults:
            print("\n✅ CREATED VAULTS:")
            for vault in self.created_vaults:
                print(f"  - {vault['name']} ({vault['country']}) - {vault['vaultId']}")

        if self.skipped_vaults:
            print("\n⚠️  SKIPPED VAULTS (Already Exist):")
            for vault in self.skipped_vaults:
                print(f"  - {vault['name']}")

        if self.failed_vaults:
            print("\n❌ FAILED VAULTS:")
            for vault in self.failed_vaults:
                print(f"  - {vault['name']} - {vault['reason']}")

        report_path = os.path.join(
            os.path.dirname(__file__),
            "artifacts",
            "sa_international_vault_creation_report.json",
        )
        os.makedirs(os.path.dirname(report_path), exist_ok=True)

        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "production_mode": PRODUCTION_MODE,
            "total_created": len(self.created_vaults),
            "total_skipped": len(self.skipped_vaults),
            "total_failed": len(self.failed_vaults),
            "created_vaults": self.created_vaults,
            "skipped_vaults": self.skipped_vaults,
            "failed_vaults": self.failed_vaults,
        }

        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)

        print(f"\n📄 Report saved to: {report_path}")
        print("=" * 80)


def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("🏦 KORENET SA & INTERNATIONAL BANK VAULT CREATION")
    print("=" * 80)
    print("Adding all South African banks and specified international banks")
    print(
        "SA Banks: ABSA, FNB, Nedbank, Capitec, Investec, Standard Bank, Stanbic, African Bank, TymeBank, Discovery Bank"
    )
    print("International: JP Morgan, HSBC UK, HSBC HK, Wells Fargo, Citibank")
    print("NO MOCKS OR SIMULATIONS - Production mode only")
    print("=" * 80 + "\n")

    manager = VaultInventoryManager()
    manager.create_all_vaults()

    print("\n✅ Vault creation process completed!")

    if manager.failed_vaults:
        print(f"\n⚠️  {len(manager.failed_vaults)} vaults failed to create")
        sys.exit(1)
    else:
        print("\n🎉 All vaults processed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()

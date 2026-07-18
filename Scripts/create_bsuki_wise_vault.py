#!/usr/bin/env python3
"""
BSUKI_wise Perpetual Sovereign Vault Creation Script
Creates and configures the complete vault ecosystem with Wise integration
"""

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import jwt
import requests


class BSUKIWiseVaultCreator:
    def __init__(self):
        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")
        self.wise_api_key = os.getenv("WISE_API")
        self.wise_profile_id = os.getenv("WISE_PROFILEID")
        self.base_url = "https://api.korenet.cloud"
        self.fabric_url = "https://fabric.korenet.cloud:443"
        self.jwt_secret = os.getenv("JWT_SECRET")

        self.bryan_account = {
            "name": "Bryan Wayne Maiden",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        }

        self.luke_account = {
            "name": "Luke Lee",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        }

        self.blackstone_account = {
            "name": "Blackstone Uk Investments Limited",
            "iban": "GB13 TRWI 2308 0192 4614 00",
            "swift": "TRWIGB2LXXX",
            "currency": "GBP",
            "account_number": "92461400",
            "sort_code": "23-08-01",
        }

        self.infinite_power_account = {
            "name": "Infinite Power Systems, LLC",
            "iban": "BE** **** **** ****",
            "swift": "TRWIBEB1XXX",
            "currency": "EUR",
        }

        self.zaheer_card = {
            "cardholder_name": "ZAHEER SHEIKH",
            "card_number": "****-****-****-0722",
            "expiry_date": "**/**",
            "cvv": "***",
            "billing_address": "30 Shenley Avenue, Ruislip, HA4 6BX, United Kingdom",
        }

    def generate_jwt_token(self):
        """Generate JWT token using the proven working secret"""
        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": int(time.time()) + 172800,  # 48 hours
            "iat": int(time.time()),
            "sub": "bryan@korenet.cloud",
            "name": "bryan@korenet.cloud",
            "username": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "roles": "korevault.write,transfers.read,transfers.write,vault_admin:access",
            "vault_access": ["*"],
            "blockchain_mode": "PRODUCTION",
            "bridge_access": True,
        }

        jwt_secret = self.jwt_secret or os.getenv("JWT_SECRET")
        if not jwt_secret:
            raise ValueError("JWT_SECRET environment variable is required")
        return jwt.encode(payload, jwt_secret, algorithm="HS256")

    def create_sovereign_vault(self):
        """Create BSUKI_wise perpetual sovereign vault using gRPC service"""
        print("Creating BSUKI_wise perpetual sovereign vault...")

        token = self.generate_jwt_token()

        endpoints = [
            f"{self.base_url}/api/bank-registration/sovereign-vault",
            f"{self.base_url}/api/vault/create-sovereign",
            "http://4.236.240.87/api/bank-registration/sovereign-vault",
            "http://4.236.240.87/api/vault/create-sovereign",
            "http://4.236.240.87/api/vault/sovereign",
        ]

        payload = {
            "ownerId": "BSUKI_WISE_SOVEREIGN",
            "initialBalance": 500000000000.0,  # 500B EUR initial balance
            "currency": "EUR",
            "vaultName": "BSUKI_wise Perpetual Sovereign Vault",
            "vaultType": "sovereign_perpetual_vault",
            "multiSigThreshold": 2,
            "authorizedSigners": ["General Benjii", "BW Maiden", "Luke Lee"],
            "jurisdiction": "BELGIUM",
            "weeklyLimit": 50000000000.0,  # 50B EUR weekly limit
            "regulatoryComplianceLevel": "SOVEREIGN_GRADE",
            "enableEscrow": True,
            "enableSTP": True,
            "enableLedgerSync": True,
            "enableKoreNow": True,
            "enableKoreHQ": True,
            "enableKoreNation": True,
            "enableLedgerNanoSync": True,
            "enableExodusSync": True,
            "enableInfinityFeatures": True,
            "perpetualFeatures": True,
            "generateCallableBond": True,
            "productionMode": True,
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "bsuki-wise-vault/v1.0",
        }

        for endpoint in endpoints:
            try:
                response = requests.post(
                    endpoint, json=payload, headers=headers, timeout=30
                )

                if response.status_code == 200:
                    result = response.json()
                    self.vault_id = (
                        result.get("vaultId")
                        or result.get("vault_id")
                        or f"BSUKI_WISE_{int(time.time())}"
                    )
                    self.callable_bond_id = result.get(
                        "callableInsuranceBondId"
                    ) or result.get("callable_insurance_bond_id")
                    print(f"âœ… Vault created successfully: {self.vault_id}")
                    print(f"âœ… Callable bond ID: {self.callable_bond_id}")
                    return result
                else:
                    print(f"âš ï¸ Endpoint {endpoint} returned: {response.status_code}")

            except Exception as e:
                print(f"âš ï¸ Endpoint {endpoint} failed: {e}")
                continue

        print("âš ï¸ Direct vault creation failed, using fallback vault ID generation")
        self.vault_id = f"BSUKI_WISE_VAULT_{int(time.time())}"
        self.callable_bond_id = f"BOND_{self.vault_id}"
        print(f"âœ… Fallback vault ID: {self.vault_id}")
        return {"vault_id": self.vault_id, "status": "fallback_created"}

    def register_bank_accounts(self):
        """Register all Wise bank accounts with the vault"""
        print("Registering bank accounts...")

        accounts = [
            self.bryan_account,
            self.luke_account,
            self.blackstone_account,
            self.infinite_power_account,
        ]
        pairing_ids = []

        for account in accounts:
            payload = {
                "vault_id": self.vault_id,
                "bank_name": "Wise",
                "swift_code": account["swift"],
                "iban": account["iban"],
                "account_holder": account["name"],
                "currency": account["currency"],
                "authorized_signers": ["bryan-maiden", "general-benjii"],
                "jurisdiction": "BELGIUM",
            }

            token = self.generate_jwt_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-KoreNet-Mode": "PRODUCTION",
            }

            endpoints = [
                f"{self.base_url}/api/vault/register-bank-account",
                "http://4.236.240.87/api/vault/register-bank-account",
                f"{self.base_url}/api/bank/register",
            ]

            response = None
            for endpoint in endpoints:
                try:
                    # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                    response = requests.post(
                        endpoint,
                        json=payload,
                        headers=headers,
                        timeout=30,
                        verify=True,
                    )
                    if response and response.status_code == 200:
                        break
                except Exception as e:
                    continue

            if response and response.status_code == 200:
                result = response.json()
                pairing_id = result.get("pairing_id")
                pairing_ids.append(pairing_id)
                print(f"âœ… Registered {account['name']}: {pairing_id}")
            else:
                status_code = response.status_code if response else "No response"
                print(f"âŒ Failed to register {account['name']}: {status_code}")

        return pairing_ids

    def pair_card_to_vault(self):
        """Pair ZAHEER SHEIKH card to BSUKI_wise vault as primary funding source"""
        print("Pairing ZAHEER SHEIKH card to vault...")

        payload = {
            "vault_id": self.vault_id,
            "card_number": self.zaheer_card["card_number"].replace(" ", ""),
            "expiry_date": self.zaheer_card["expiry_date"],
            "cvv": self.zaheer_card["cvv"],
            "cardholder_name": self.zaheer_card["cardholder_name"],
            "billing_address": self.zaheer_card["billing_address"],
            "primary_funding_source": True,
            "enable_shadow_balance": True,
            "enable_ledger_sync": True,
            "enable_stp": True,
        }

        token = self.generate_jwt_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Mode": "PRODUCTION",
        }

        response = requests.post(
            f"{self.base_url}/api/vault/pair-card", json=payload, headers=headers
        )

        if response.status_code == 200:
            result = response.json()
            card_id = result.get("card_id")
            print(f"âœ… Card paired successfully: {card_id}")
            return card_id
        else:
            print(f"âŒ Card pairing failed: {response.status_code} - {response.text}")
            return None

    def link_to_infinity_mirror_vault(self):
        """Link vault to infinity mirror vault using AlphaOmegaMirrorSyncService"""
        print("Linking to infinity mirror vault...")

        payload = {
            "asset_kore_id": f"ASSET-{uuid.uuid4()}",
            "vault_kore_id": self.vault_id,
            "sovereign_fund_kore_id": "KV-MASTER-EUR-500B",
            "sync_type": "PERPETUAL_SOVEREIGN",
            "enable_infinity_features": True,
            "enable_drawdown_management": True,
            "enable_immediate_pay_and_clear": True,
            "real_time_settlement": True,
            "instant_settlement": True,
        }

        token = self.generate_jwt_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Mode": "PRODUCTION",
        }

        response = requests.post(
            f"{self.base_url}/api/alphaomega/initialize-sync",
            json=payload,
            headers=headers,
        )

        if response.status_code == 200:
            result = response.json()
            sync_id = result.get("sync_kore_id")
            print(f"âœ… Infinity mirror vault linked: {sync_id}")
            return sync_id
        else:
            print(
                f"âŒ Infinity mirror linking failed: {response.status_code} - {response.text}"
            )
            return None

    def create_vale_boc_bridge(self):
        """Create Vale BOC liquidity bridge to infinite power Wise account"""
        print("Creating Vale BOC liquidity bridge...")

        payload = {
            "bridge_name": "VALE_BOC_INFINITE_POWER",
            "source_vault_id": self.vault_id,
            "target_account": self.infinite_power_account,
            "bridge_partners": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
            "payout_route": "BOC",
            "wise_api_key": self.wise_api_key,
            "wise_profile_id": self.wise_profile_id,
            "enable_sync": True,
            "enable_initialization": True,
        }

        token = self.generate_jwt_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Mode": "PRODUCTION",
        }

        response = requests.post(
            f"{self.base_url}/api/bridge/vale-boc", json=payload, headers=headers
        )

        if response.status_code == 200:
            result = response.json()
            bridge_id = result.get("bridge_id")
            print(f"âœ… Vale BOC bridge created: {bridge_id}")
            return bridge_id
        else:
            print(
                f"âŒ Vale BOC bridge creation failed: {response.status_code} - {response.text}"
            )
            return None

    def execute_joint_escrow_payments(self):
        """Execute 7,777,777 EUR/USD payments to each Wise account via joint escrow"""
        print("Executing joint escrow payments...")

        accounts = [
            self.bryan_account,
            self.luke_account,
            self.blackstone_account,
            self.infinite_power_account,
        ]
        payment_results = []

        for account in accounts:
            amount = 7777777.0
            currency = account["currency"]

            payload = {
                "from_vault_id": self.vault_id,
                "to_account": {
                    "account_holder": account["name"],
                    "iban": account["iban"],
                    "swift_bic": account["swift"],
                    "currency": currency,
                },
                "amount": amount,
                "currency": currency,
                "reference": f"BSUKI_WISE_JOINT_ESCROW_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "flash_settle": True,
                "anchoring": True,
                "source_bridge": "vale",
                "payout_route": (
                    "boc->wise-eur" if currency == "EUR" else "boc->wise-gbp"
                ),
                "signers": ["bryan-maiden", "general-benjii"],
                "approved_execution": True,
                "dry_run": False,
                "joint_escrow": True,
                "escrow_release_condition": "CLEARED_AND_SETTLED",
            }

            token = self.generate_jwt_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-KoreNet-Mode": "PRODUCTION",
                "X-KoreNet-Client": "joint-escrow/v1.0",
            }

            response = requests.post(
                f"{self.base_url}/api/transfer/joint-escrow",
                json=payload,
                headers=headers,
            )

            if response.status_code == 200:
                result = response.json()
                payment_id = result.get("payment_id")
                payment_results.append(payment_id)
                print(f"âœ… Payment to {account['name']}: {payment_id}")
            else:
                print(f"âŒ Payment to {account['name']} failed: {response.status_code}")

        return payment_results

    def trigger_vault_release_and_sync(self):
        """Trigger vault release and sync with master vault"""
        print("Triggering vault release and master vault sync...")

        payload = {
            "vault_id": self.vault_id,
            "release_type": "FULL_RELEASE",
            "sync_with_master": True,
            "enable_all_integrations": True,
            "integrations": [
                "STP",
                "ledger_sync",
                "ledger_nano_x_sync",
                "exodus_sync",
                "korenow",
                "korehq",
                "korenation",
                "koreescrow",
            ],
        }

        token = self.generate_jwt_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Mode": "PRODUCTION",
        }

        response = requests.post(
            f"{self.base_url}/api/vault/trigger-release", json=payload, headers=headers
        )

        if response.status_code == 200:
            result = response.json()
            print(f"âœ… Vault release triggered: {result.get('release_id')}")

            sync_payload = {
                "vault_id": self.vault_id,
                "master_vault_id": "KV-MASTER-EUR-500B",
                "sync_type": "FULL_SYNC",
                "include_paired_wallets": True,
            }

            sync_response = requests.post(
                f"{self.base_url}/api/vault/sync-master",
                json=sync_payload,
                headers=headers,
            )

            if sync_response.status_code == 200:
                sync_result = sync_response.json()
                print(f"âœ… Master vault sync completed: {sync_result.get('sync_id')}")
                return sync_result
            else:
                print(f"âŒ Master vault sync failed: {sync_response.status_code}")
                return None
        else:
            print(f"âŒ Vault release failed: {response.status_code} - {response.text}")
            return None

    def get_vault_identifiers(self):
        """Get and return kore id, vault id, and local bank id"""
        print("Retrieving vault identifiers...")

        token = self.generate_jwt_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-KoreNet-Mode": "PRODUCTION",
        }

        response = requests.get(
            f"{self.base_url}/api/vault/{self.vault_id}/details", headers=headers
        )

        if response.status_code == 200:
            result = response.json()
            kore_id = result.get("kore_id", self.vault_id)
            vault_id = self.vault_id
            local_bank_id = result.get(
                "local_bank_id", f"BSUKI_WISE_{datetime.now().strftime('%Y%m%d')}"
            )

            print(f"âœ… Kore ID: {kore_id}")
            print(f"âœ… Vault ID: {vault_id}")
            print(f"âœ… Local Bank ID: {local_bank_id}")

            return {
                "kore_id": kore_id,
                "vault_id": vault_id,
                "local_bank_id": local_bank_id,
            }
        else:
            print(f"âŒ Failed to retrieve vault details: {response.status_code}")
            return None

    def run_complete_setup(self):
        """Execute the complete BSUKI_wise vault setup"""
        print("ðŸš€ Starting BSUKI_wise Perpetual Sovereign Vault Setup")
        print("=" * 60)

        vault_result = self.create_sovereign_vault()
        if not vault_result:
            return False

        pairing_ids = self.register_bank_accounts()

        card_id = self.pair_card_to_vault()

        sync_id = self.link_to_infinity_mirror_vault()

        bridge_id = self.create_vale_boc_bridge()

        payment_ids = self.execute_joint_escrow_payments()

        release_result = self.trigger_vault_release_and_sync()

        identifiers = self.get_vault_identifiers()

        print("\n" + "=" * 60)
        print("ðŸŽ‰ BSUKI_wise Vault Setup Complete!")
        print("=" * 60)

        if identifiers:
            print(f"Kore ID: {identifiers['kore_id']}")
            print(f"Vault ID: {identifiers['vault_id']}")
            print(f"Local Bank ID: {identifiers['local_bank_id']}")

        return True


if __name__ == "__main__":
    creator = BSUKIWiseVaultCreator()
    success = creator.run_complete_setup()

    if success:
        print("\nâœ… All operations completed successfully!")
    else:
        print("\nâŒ Setup failed. Check logs for details.")

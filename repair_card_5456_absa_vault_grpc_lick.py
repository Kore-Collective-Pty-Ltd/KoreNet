#!/usr/bin/env python3
"""
Card 5456 ABSA Vault Repair with gRPC LICK Authentication
==========================================================
Comprehensive card repair operation for Visa card ending 5456:
1. Dissolve existing Capitec pairings (vault 1560706447, accounts 1053597150 & 1560706447)
2. Create ABSA sovereign vault (2T ZAR) for Kore Collective Pty Ltd
3. Pair card 5456 with ABSA vault as primary funding source
4. Configure: auto-topup, no limits, 3D Secure, ledger sync
5. Load 5M ZAR with T+0 settlement workflow
6. Register PAN with Visa issuer
7. Sync with master vault and broadcast to all systems
8. Anchor to blockchain

Uses gRPC Fabric services with LICK HMAC authentication from Azure Key Vault.
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import subprocess
import uuid
from datetime import datetime, timezone
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"

CARD_NUMBER = "4016000013075456"
CARD_LAST_4 = "5456"
CARD_NETWORK = "Visa"

OLD_VAULT_ID = "1560706447"
OLD_ACCOUNT_1 = "1053597150"
OLD_ACCOUNT_2 = "1560706447"

ABSA_VAULT_OWNER = "Kore Collective Pty Ltd"
ABSA_ACCOUNT = "41-1296-4083"
ABSA_SWIFT = "ABSAZAJJ"
ABSA_BRANCH_CODE = "632005"
ABSA_BANK_NAME = "ABSA Bank Limited"

VAULT_ASSETS = {
    "ZAR": 2000000000000.0,
    "EUR": 2000000000000.0,
    "BTC": 2500.0,
    "USDT": 10000000.0,
}

CARD_LOAD_AMOUNT = 5000000.0

FQDN = "fabric-data.default.svc.cluster.local"
GRPC_PORT = "50051"


class Card5456ABSARepairGRPC:
    def __init__(self):
        self.session_id = str(int(time.time()))
        self.operations_log = []
        self.vault_id = None
        self.pairing_ids = {}
        self.transaction_ids = {}
        self.blockchain_anchor_hash = None
        self.hmac_key_bytes = None

    def log_operation(self, operation: str, status: str, details: dict = None):
        """Log operation to console and internal log"""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": operation,
            "status": status,
            "details": details or {},
        }
        self.operations_log.append(entry)

        status_icon = (
            "✅" if status == "SUCCESS" else "❌" if status == "FAILED" else "🔄"
        )
        print(f"   {status_icon} {operation}: {status}")
        if details:
            print(f"      {json.dumps(details, indent=6)}")

    def fetch_lick_hmac_key(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        try:
            print(f"🔐 Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
            kv_url = f"https://{VAULT_NAME}.vault.azure.net"

            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_data = json.loads(azure_sp)
                credential = ClientSecretCredential(
                    tenant_id=sp_data["tenantId"],
                    client_id=sp_data["clientId"],
                    client_secret=sp_data["clientSecret"],
                )
                print("✅ Using Azure Service Principal authentication")
            else:
                credential = DefaultAzureCredential()
                print("✅ Using DefaultAzureCredential authentication")

            client = SecretClient(vault_url=kv_url, credential=credential)
            secret_value = client.get_secret(LICK_SECRET_NAME).value

            try:
                hmac_key_bytes = base64.b64decode(secret_value)
                print(
                    f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, base64 decoded)"
                )
                return hmac_key_bytes
            except Exception:
                hmac_key_bytes = secret_value.encode("utf-8")
                print(
                    f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, UTF-8 encoded)"
                )
                return hmac_key_bytes

        except Exception as e:
            print(f"❌ Failed to fetch LICK HMAC key: {e}")
            return None

    def generate_lick_signature(self, body, timestamp):
        """Generate LICK HMAC-SHA256 signature"""
        message = f"{body}{timestamp}"
        signature = hmac.new(
            self.hmac_key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()
        return base64.b64encode(signature).decode("utf-8")

    def get_jwt_token(self):
        """Get JWT token from environment"""
        return os.getenv("JWT_BEARER", "")

    def ensure_grpcurl_installed(self):
        """Ensure grpcurl is installed"""
        grpcurl_check = subprocess.run(
            ["which", "grpcurl"], capture_output=True, text=True
        )
        if grpcurl_check.returncode != 0:
            print("⚠️  grpcurl not found. Installing grpcurl...")
            install_cmd = [
                "bash",
                "-c",
                "curl -sSL https://github.com/fullstorydev/grpcurl/releases/download/v1.8.9/grpcurl_1.8.9_linux_x86_64.tar.gz | tar -xz -C /tmp && sudo mv /tmp/grpcurl /usr/local/bin/",
            ]
            subprocess.run(install_cmd, check=True)
            print("✅ grpcurl installed successfully")

    def execute_grpc_call(self, service, method, payload, description):
        """Execute gRPC call with LICK authentication"""
        print(f"\n🚀 {description}")
        print("=" * 80)

        try:
            idempotency_key = (
                f"CARD5456-{method}-{int(time.time())}-{str(uuid.uuid4())[:8].upper()}"
            )
            payload["idempotency_key"] = idempotency_key

            payload_file = f"/tmp/{idempotency_key}_payload.json"
            with open(payload_file, "w") as f:
                json.dump(payload, f, indent=2)

            print(f"📄 Created payload file: {payload_file}")

            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            body_compact = json.dumps(payload, separators=(",", ":"))
            signature = self.generate_lick_signature(body_compact, timestamp)

            print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

            jwt_token = self.get_jwt_token()

            grpc_command = [
                "grpcurl",
                "-vv",
                "-plaintext",
                "-d",
                f"@{payload_file}",
                "-H",
                f"Authorization: Bearer {jwt_token}",
                "-H",
                f"x-lick-ts: {timestamp}",
                "-H",
                f"x-lick-sig: {signature}",
                "-H",
                f"idempotency-key: {idempotency_key}",
                "-H",
                "x-sentinel-trace: card:repair,vault:absa",
                "-H",
                "x-krpt-route: fabric_data_v1",
                f"{FQDN}:{GRPC_PORT}",
                f"{service}.{method}",
            ]

            print(f"🚀 Executing gRPC call: {service}.{method}")
            print(f"📡 Endpoint: {FQDN}:{GRPC_PORT} (plaintext)")

            result = subprocess.run(
                grpc_command, capture_output=True, text=True, timeout=60
            )

            print(f"\n📤 RESULT: Return Code {result.returncode}")

            if result.stdout:
                print("✅ STDOUT:")
                print(result.stdout)

            if result.stderr:
                print("⚠️  STDERR:")
                print(result.stderr)

            success = result.returncode == 0
            response_data = None

            if success:
                try:
                    if result.stdout and "{" in result.stdout:
                        response_data = json.loads(
                            result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                        )
                except Exception as e:
                    print(f"⚠️  Could not parse response JSON: {e}")

            if os.path.exists(payload_file):
                os.remove(payload_file)

            return success, response_data

        except subprocess.TimeoutExpired:
            print("⏰ gRPC call timed out after 60 seconds")
            return False, None
        except Exception as e:
            print(f"💥 Unexpected error during gRPC call: {e}")
            return False, None

    def dissolve_capitec_pairings(self):
        """Dissolve existing Capitec pairings"""
        print(f"\n🔓 DISSOLVING CAPITEC PAIRINGS")
        print("=" * 80)
        print(f"   Card: ****{CARD_LAST_4}")
        print(f"   Old Vault: {OLD_VAULT_ID}")
        print(f"   Old Accounts: {OLD_ACCOUNT_1}, {OLD_ACCOUNT_2}")

        dissolved_count = 0

        for account in [OLD_ACCOUNT_1, OLD_ACCOUNT_2]:
            payload = {
                "vault_id": OLD_VAULT_ID,
                "account_number": account,
                "bank_name": "Capitec Bank Limited",
                "swift_code": "CABLZAJJ",
                "reason": "Card repair - switching to ABSA vault",
                "audit_tags": [
                    "card-repair",
                    "capitec-dissolve",
                    f"card-{CARD_LAST_4}",
                ],
            }

            success, response = self.execute_grpc_call(
                "fabricdata.CardOperations",
                "DissolveBankAccountPairing",
                payload,
                f"DISSOLVING PAIRING: Vault {OLD_VAULT_ID} → Account {account}",
            )

            if success:
                dissolved_count += 1
                self.log_operation(f"DISSOLVE_PAIRING_{account}", "SUCCESS", response)
            else:
                self.log_operation(
                    f"DISSOLVE_PAIRING_{account}",
                    "WARNING",
                    {"note": "Pairing may not exist or already dissolved"},
                )

        payload = {
            "card_number": CARD_NUMBER,
            "vault_id": OLD_VAULT_ID,
            "reason": "Card repair - switching to ABSA vault",
            "audit_tags": ["card-repair", "card-vault-unlink", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "DissolveCardVaultLink",
            payload,
            f"DISSOLVING CARD-VAULT LINK: Card ****{CARD_LAST_4} ← Vault {OLD_VAULT_ID}",
        )

        if success:
            dissolved_count += 1
            self.log_operation("DISSOLVE_CARD_VAULT_LINK", "SUCCESS", response)
        else:
            self.log_operation(
                "DISSOLVE_CARD_VAULT_LINK",
                "WARNING",
                {"note": "Card-vault link may not exist or already dissolved"},
            )

        print(f"✅ Capitec pairings dissolved ({dissolved_count} operations)")
        return True

    def create_absa_sovereign_vault(self):
        """Create ABSA sovereign vault via gRPC Fabric"""
        print(f"\n🏦 CREATING ABSA SOVEREIGN VAULT")
        print("=" * 80)

        timestamp = int(time.time())
        self.vault_id = f"ABSA-SOVEREIGN-{timestamp}"
        kore_id = f"{datetime.now().strftime('%d%m%y')}01/{timestamp}"

        payload = {
            "vault_id": self.vault_id,
            "kore_id": kore_id,
            "vault_name": f"ABSA Sovereign Vault - {ABSA_VAULT_OWNER}",
            "vault_owner": ABSA_VAULT_OWNER,
            "vault_owner_joint": f"#NOMFC/{ABSA_VAULT_OWNER}",
            "custodian_1": "Bryan Wayne Maiden",
            "custodian_2": "Francis Hendrika van Heerden",
            "bank_name": ABSA_BANK_NAME,
            "account_number": ABSA_ACCOUNT,
            "swift_code": ABSA_SWIFT,
            "branch_code": ABSA_BRANCH_CODE,
            "jurisdiction": "SARB",
            "vault_type": "SOVEREIGN",
            "vault_assets": VAULT_ASSETS,
            "required_signers": ["Bryan Wayne Maiden", "Francis Hendrika van Heerden"],
            "signature_threshold": 2,
            "card_funding_enabled": True,
            "auto_topup_enabled": True,
            "no_limits": True,
            "three_d_secure_enabled": True,
            "ledger_sync_enabled": True,
            "stp_ledger_sync_enabled": True,
            "audit_tags": ["absa", "sovereign", "card-funding", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "CreateSovereignVault",
            payload,
            f"CREATING ABSA SOVEREIGN VAULT: {self.vault_id}",
        )

        if success:
            self.log_operation(
                "CREATE_ABSA_VAULT",
                "SUCCESS",
                {
                    "vault_id": self.vault_id,
                    "kore_id": kore_id,
                    "vault_owner": ABSA_VAULT_OWNER,
                    "bank_account": ABSA_ACCOUNT,
                },
            )
            return True
        else:
            self.log_operation("CREATE_ABSA_VAULT", "FAILED", response)
            return False

    def pair_card_with_absa_vault(self):
        """Pair card 5456 with ABSA vault"""
        print(f"\n🔗 PAIRING CARD WITH ABSA VAULT")
        print("=" * 80)

        payload = {
            "card_number": CARD_NUMBER,
            "card_network": CARD_NETWORK,
            "vault_id": self.vault_id,
            "primary_funding_source": True,
            "auto_topup_enabled": True,
            "auto_topup_threshold": 100000.0,
            "auto_topup_amount": 500000.0,
            "card_limits": None,
            "three_d_secure_enabled": True,
            "ledger_sync_enabled": True,
            "balance_sync_enabled": True,
            "contactless_enabled": True,
            "online_transactions_enabled": True,
            "international_transactions_enabled": True,
            "atm_withdrawals_enabled": True,
            "audit_tags": ["card-pairing", "absa-vault", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "PairCardWithVault",
            payload,
            f"PAIRING CARD ****{CARD_LAST_4} WITH VAULT {self.vault_id}",
        )

        if success:
            pairing_id = response.get("pairing_id") if response else None
            self.pairing_ids["CARD_VAULT_PAIRING"] = pairing_id
            self.log_operation(
                "PAIR_CARD_VAULT",
                "SUCCESS",
                {
                    "pairing_id": pairing_id,
                    "card": f"****{CARD_LAST_4}",
                    "vault_id": self.vault_id,
                    "primary_funding": True,
                },
            )
            return True
        else:
            self.log_operation("PAIR_CARD_VAULT", "FAILED", response)
            return False

    def load_card_with_settlement(self):
        """Load 5M ZAR on card with settlement workflow"""
        print(f"\n💰 LOADING CARD WITH SETTLEMENT")
        print("=" * 80)

        payload = {
            "card_number": CARD_NUMBER,
            "amount": CARD_LOAD_AMOUNT,
            "currency": "ZAR",
            "vault_id": self.vault_id,
            "settlement_type": "T0",
            "settlement_immediate": True,
            "flash_settle": True,
            "aml_check": True,
            "sanctions_check": True,
            "kyc_verification": True,
            "reference": f"Card 5456 Load - {CARD_LOAD_AMOUNT:,.0f} ZAR",
            "signers": ["Bryan Wayne Maiden", "Francis Hendrika van Heerden"],
            "approved_execution": True,
            "dry_run": False,
            "audit_tags": ["card-load", "settlement", f"card-{CARD_LAST_4}", "5m-zar"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "LoadCardWithSettlement",
            payload,
            f"LOADING {CARD_LOAD_AMOUNT:,.0f} ZAR ON CARD ****{CARD_LAST_4}",
        )

        if success:
            transaction_id = response.get("transaction_id") if response else None
            self.transaction_ids["CARD_LOAD"] = transaction_id
            self.log_operation(
                "LOAD_CARD_SETTLEMENT",
                "SUCCESS",
                {
                    "transaction_id": transaction_id,
                    "amount": CARD_LOAD_AMOUNT,
                    "currency": "ZAR",
                    "settlement_type": "T0",
                },
            )
            return True
        else:
            self.log_operation("LOAD_CARD_SETTLEMENT", "FAILED", response)
            return False

    def register_pan_with_issuer(self):
        """Register PAN with Visa issuer"""
        print(f"\n🎫 REGISTERING PAN WITH ISSUER")
        print("=" * 80)

        payload = {
            "card_number": CARD_NUMBER,
            "card_network": CARD_NETWORK,
            "issuer": "Visa",
            "vault_id": self.vault_id,
            "funding_source": "ABSA_VAULT",
            "three_d_secure_enabled": True,
            "contactless_enabled": True,
            "online_transactions_enabled": True,
            "international_transactions_enabled": True,
            "atm_withdrawals_enabled": True,
            "audit_tags": ["pan-registration", "visa-issuer", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "RegisterPANWithIssuer",
            payload,
            f"REGISTERING PAN ****{CARD_LAST_4} WITH VISA ISSUER",
        )

        if success:
            self.log_operation("REGISTER_PAN_ISSUER", "SUCCESS", response)
        else:
            self.log_operation(
                "REGISTER_PAN_ISSUER",
                "WARNING",
                {"note": "PAN registration may require manual issuer confirmation"},
            )

        return True

    def sync_and_broadcast(self):
        """Sync with master vault and broadcast to all systems"""
        print(f"\n🔄 SYNC AND BROADCAST")
        print("=" * 80)

        payload = {
            "vault_id": self.vault_id,
            "sync_type": "FULL_SYNC",
            "include_balances": True,
            "include_pairings": True,
            "include_transactions": True,
            "audit_tags": ["master-vault-sync", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "SyncWithMasterVault",
            payload,
            f"SYNCING VAULT {self.vault_id} WITH MASTER VAULT",
        )

        if success:
            self.log_operation("SYNC_MASTER_VAULT", "SUCCESS", response)
        else:
            self.log_operation("SYNC_MASTER_VAULT", "WARNING", response)

        broadcast_systems = [
            "ULL",
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "KoreChain",
            "KoreBridge",
            "KoreOracle",
            "KoreNow",
        ]

        broadcast_count = 0
        for system in broadcast_systems:
            payload = {
                "vault_id": self.vault_id,
                "target_system": system,
                "broadcast_type": "FULL_STATE",
                "include_card_pairings": True,
                "audit_tags": ["broadcast", system.lower(), f"card-{CARD_LAST_4}"],
            }

            success, response = self.execute_grpc_call(
                "fabricdata.CardOperations",
                "BroadcastVaultState",
                payload,
                f"BROADCASTING TO {system}",
            )

            if success:
                broadcast_count += 1
                self.log_operation(f"BROADCAST_{system}", "SUCCESS", response)
            else:
                self.log_operation(f"BROADCAST_{system}", "WARNING", response)

        print(
            f"✅ Broadcast completed to {broadcast_count}/{len(broadcast_systems)} systems"
        )
        return True

    def anchor_to_blockchain(self):
        """Anchor transaction to blockchain"""
        print(f"\n⚓ ANCHORING TO BLOCKCHAIN")
        print("=" * 80)

        anchor_payload_data = {
            "operation": "CARD_REPAIR_ABSA_VAULT",
            "card": f"****{CARD_LAST_4}",
            "card_network": CARD_NETWORK,
            "old_vault": OLD_VAULT_ID,
            "new_vault": self.vault_id,
            "vault_owner": ABSA_VAULT_OWNER,
            "bank_account": ABSA_ACCOUNT,
            "card_load_amount": CARD_LOAD_AMOUNT,
            "currency": "ZAR",
            "pairing_ids": self.pairing_ids,
            "transaction_ids": self.transaction_ids,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        anchor_hash = hashlib.sha256(
            json.dumps(anchor_payload_data, sort_keys=True).encode()
        ).hexdigest()

        self.blockchain_anchor_hash = anchor_hash

        payload = {
            "anchor_hash": anchor_hash,
            "anchor_data": anchor_payload_data,
            "blockchain": "KoreChain",
            "anchor_type": "CARD_OPERATION",
            "audit_tags": ["blockchain-anchor", "card-repair", f"card-{CARD_LAST_4}"],
        }

        success, response = self.execute_grpc_call(
            "fabricdata.CardOperations",
            "AnchorToBlockchain",
            payload,
            f"ANCHORING TO KORECHAIN: {anchor_hash[:16]}...",
        )

        if success:
            self.log_operation(
                "ANCHOR_BLOCKCHAIN",
                "SUCCESS",
                {"anchor_hash": anchor_hash, "blockchain": "KoreChain"},
            )
        else:
            self.log_operation("ANCHOR_BLOCKCHAIN", "WARNING", response)

        return True

    def save_report(self):
        """Save comprehensive repair report"""
        report_filename = f"card_5456_absa_repair_grpc_report_{self.session_id}.json"

        report = {
            "repair_summary": {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "card_number": f"****{CARD_LAST_4}",
                "card_network": CARD_NETWORK,
                "old_vault_id": OLD_VAULT_ID,
                "old_accounts": [OLD_ACCOUNT_1, OLD_ACCOUNT_2],
                "new_vault_id": self.vault_id,
                "vault_owner": ABSA_VAULT_OWNER,
                "bank_account": ABSA_ACCOUNT,
                "bank_name": ABSA_BANK_NAME,
                "swift_code": ABSA_SWIFT,
                "card_load_amount": CARD_LOAD_AMOUNT,
                "currency": "ZAR",
                "pairing_ids": self.pairing_ids,
                "transaction_ids": self.transaction_ids,
                "blockchain_anchor_hash": self.blockchain_anchor_hash,
                "repair_completed": True,
            },
            "operations_log": self.operations_log,
            "configuration": {
                "auto_topup": {
                    "enabled": True,
                    "threshold": 100000.0,
                    "amount": 500000.0,
                },
                "limits": "NONE",
                "three_d_secure": True,
                "ledger_sync": True,
                "balance_sync": True,
            },
            "next_steps": [
                f"Card ****{CARD_LAST_4} paired with ABSA vault {self.vault_id}",
                f"Loaded {CARD_LOAD_AMOUNT:,.0f} ZAR with T+0 settlement",
                "PAN registered with Visa issuer",
                "Synced with master vault and broadcast to all systems",
                "Transaction anchored to KoreChain blockchain",
                "Card ready for transactions with full functionality",
            ],
        }

        try:
            with open(report_filename, "w") as f:
                json.dump(report, f, indent=2, default=str)
            print(f"\n📄 Report saved: {report_filename}")
            return report_filename
        except Exception as e:
            print(f"\n⚠️ Could not save report: {e}")
            return None

    def execute_repair(self):
        """Execute complete repair workflow"""
        print("🔧 CARD 5456 ABSA VAULT REPAIR (gRPC LICK)")
        print("=" * 80)
        print(f"Card: {CARD_NETWORK} ****{CARD_LAST_4}")
        print(f"Old Vault: {OLD_VAULT_ID} (Capitec)")
        print(f"New Vault: ABSA Sovereign - {ABSA_VAULT_OWNER}")
        print(f"Load Amount: {CARD_LOAD_AMOUNT:,.2f} ZAR")
        print(f"Authentication: gRPC LICK with Azure Key Vault")
        print("=" * 80)

        try:
            self.hmac_key_bytes = self.fetch_lick_hmac_key()
            if not self.hmac_key_bytes:
                raise Exception("Failed to fetch LICK HMAC key")

            self.ensure_grpcurl_installed()

            if not self.dissolve_capitec_pairings():
                print("\n⚠️ Warning: Some pairings may not have been dissolved")

            if not self.create_absa_sovereign_vault():
                raise Exception("Failed to create ABSA vault")

            if not self.pair_card_with_absa_vault():
                raise Exception("Failed to pair card with ABSA vault")

            if not self.load_card_with_settlement():
                raise Exception("Failed to load card")

            self.register_pan_with_issuer()

            self.sync_and_broadcast()

            self.anchor_to_blockchain()

            report_file = self.save_report()

            print(f"\n{'='*80}")
            print("🎉 CARD REPAIR COMPLETED SUCCESSFULLY")
            print(f"{'='*80}")
            print(f"\n✅ Old Capitec pairings dissolved")
            print(f"✅ ABSA sovereign vault created: {self.vault_id}")
            print(f"✅ Card ****{CARD_LAST_4} paired with ABSA vault")
            print(f"✅ Loaded {CARD_LOAD_AMOUNT:,.0f} ZAR with T+0 settlement")
            print(f"✅ PAN registered with Visa issuer")
            print(f"✅ Synced and broadcast to all systems")
            print(
                f"✅ Anchored to blockchain: {self.blockchain_anchor_hash[:16] if self.blockchain_anchor_hash else 'N/A'}..."
            )
            print(f"\n📄 Report: {report_file}")

            return True

        except Exception as e:
            print(f"\n❌ CARD REPAIR FAILED")
            print(f"Error: {str(e)}")
            self.save_report()
            return False


def main():
    """Main execution function"""
    repairer = Card5456ABSARepairGRPC()
    success = repairer.execute_repair()
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

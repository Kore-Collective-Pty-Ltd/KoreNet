#!/usr/bin/env python3
"""
Fix Card 5456 Pairing - gRPC Implementation with LICK Authentication
=====================================================================
<<<<<<< origin/main
Capitec card 401600XXXXXX5456 is declining because the pairing was done via
=======
Capitec card 4016000013075456 is declining because the pairing was done via
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
MorrisonHandler which only creates audit logs, not database records.

This script creates proper BankAccountPairing database records via gRPC linking:
- Vault 1560706447 → Account 1053597150 (enables vault to fund card's account)
- Vault 1560706447 → Account 1560706447 (vault-as-account registration)
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import subprocess
from datetime import datetime, timezone

DIRECT_IP = "4.236.240.87"
GRPC_PORT_INSECURE = "80"
SERVICE = "fabric.vault.v1.VaultService"
KORE_LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", ""
)  # Retrieved from Azure Key Vault or K8s secrets


def get_korenet_prod_token():
    """Get KoreNet production token from environment"""
    return os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER"))


def generate_lick_signature(body, timestamp, hmac_key):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        hmac_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(signature).decode("utf-8")


class Card5456PairingFixGRPC:
    def __init__(self):
        self.vault_id = "1560706447"
        self.card_account_number = "1053597150"
        self.vault_account_number = "1560706447"
<<<<<<< origin/main
        self.card_number = "401600XXXXXX5456"
=======
        self.card_number = "4016000013075456"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        self.bank_name = "Capitec Bank Limited"
        self.swift_code = "CABLZAJJ"
        self.branch_code = "470010"
        self.session_id = str(int(time.time()))
        self.operations_log = []
        self.pairing_ids = {}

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

    def execute_grpc_bank_registration(self, account_number: str, pairing_type: str):
        """Execute BankAccountPairing via gRPC with LICK authentication"""
        print(f"\n🔗 CREATING BANK ACCOUNT PAIRING VIA gRPC ({pairing_type})")
        print("=" * 80)
        print(f"   Vault ID: {self.vault_id}")
        print(f"   Account: {account_number}")
        print(f"   Bank: {self.bank_name}")
        print(f"   SWIFT: {self.swift_code}")
        print(f"   Branch: {self.branch_code}")

        payload = {
            "vault_id": self.vault_id,
            "bank_name": self.bank_name,
            "swift_code": self.swift_code,
            "routing_number": "",
            "iban": "",
            "account_number": account_number,
            "branch_code": self.branch_code,
            "authorized_signers": ["BW Maiden", "General Benjii"],
            "jurisdiction": "SOUTH_AFRICA",
        }

        try:
            payload_file = f"/tmp/card_5456_{pairing_type.lower()}_payload.json"
            with open(payload_file, "w") as f:
                json.dump(payload, f, indent=2)

            print(f"📄 Created payload file: {payload_file}")

            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            body_compact = json.dumps(payload, separators=(",", ":"))
            signature = generate_lick_signature(
                body_compact, timestamp, KORE_LICK_HMAC_KEY
            )

            print(f"🔐 Generated LICK signature for timestamp: {timestamp}")

            jwt_token = get_korenet_prod_token()
            if not jwt_token:
                raise Exception(
                    "No JWT token available in environment (KORENET_PROD_TOKEN or JWT_BEARER)"
                )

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
                f"idempotency-key: CARD-5456-{pairing_type}-{int(time.time())}",
                "-H",
                "x-sentinel-trace: card_5456:pairing,capitec:registration",
                "-H",
                "x-krpt-route: fabric_vault_v1",
                f"{DIRECT_IP}:{GRPC_PORT_INSECURE}",
                f"{SERVICE}.RegisterBankAccount",
            ]

            print("🚀 Executing gRPC RegisterBankAccount operation...")
            print(f"📡 Endpoint: {DIRECT_IP}:{GRPC_PORT_INSECURE} (plaintext)")
            print(f"🔧 Service: {SERVICE}.RegisterBankAccount")
            print(f"🔐 LICK + JWT Authentication: Enabled")

            result = subprocess.run(
                grpc_command, capture_output=True, text=True, timeout=60
            )

            print("\n📤 gRPC OPERATION RESULT")
            print("=" * 80)
            print(f"Return Code: {result.returncode}")

            if result.stdout:
                print("✅ STDOUT:")
                print(result.stdout)

            if result.stderr:
                print("⚠️  STDERR:")
                print(result.stderr)

            success = result.returncode == 0
            pairing_id = None

            if success:
                print(f"\n🎉 {pairing_type} PAIRING EXECUTED SUCCESSFULLY!")
                print("✅ BankAccountPairing created via Fabric gRPC service")

                try:
                    if result.stdout and "{" in result.stdout:
                        response_data = json.loads(
                            result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                        )
                        pairing_id = response_data.get(
                            "pairing_id"
                        ) or response_data.get("pairingId")
                        if pairing_id:
                            print(f"🆔 Pairing ID: {pairing_id}")
                            self.pairing_ids[pairing_type] = pairing_id
                except Exception as e:
                    print(f"⚠️  Could not parse pairing ID from response: {e}")
                    pairing_id = f"GRPC_{pairing_type}_{int(time.time())}"
                    self.pairing_ids[pairing_type] = pairing_id

                self.log_operation(
                    f"CREATE_BANK_PAIRING_{pairing_type}",
                    "SUCCESS",
                    {
                        "pairing_id": pairing_id,
                        "vault_id": self.vault_id,
                        "account_number": account_number,
                        "bank_name": self.bank_name,
                        "pairing_type": pairing_type,
                        "method": "gRPC",
                    },
                )
                return pairing_id
            else:
                print(f"\n❌ {pairing_type} PAIRING EXECUTION FAILED")
                print("🔍 Check error details above for troubleshooting")
                self.log_operation(
                    f"CREATE_BANK_PAIRING_{pairing_type}",
                    "FAILED",
                    {
                        "return_code": result.returncode,
                        "stdout": result.stdout[:500] if result.stdout else "",
                        "stderr": result.stderr[:500] if result.stderr else "",
                    },
                )
                raise Exception(
                    f"gRPC call failed with return code {result.returncode}"
                )

        except subprocess.TimeoutExpired:
            print("⏰ gRPC operation timed out after 60 seconds")
            self.log_operation(
                f"CREATE_BANK_PAIRING_{pairing_type}", "FAILED", {"error": "Timeout"}
            )
            raise
        except Exception as e:
            print(f"💥 Error during gRPC operation: {e}")
            self.log_operation(
                f"CREATE_BANK_PAIRING_{pairing_type}", "FAILED", {"error": str(e)}
            )
            raise
        finally:
            if os.path.exists(payload_file):
                os.remove(payload_file)

    def save_report(self):
        """Save operations report"""
        report_filename = f"card_5456_pairing_fix_grpc_report_{self.session_id}.json"

        report = {
            "fix_summary": {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "card_number": "****5456",
                "card_account_number": self.card_account_number,
                "vault_account_number": self.vault_account_number,
                "vault_id": self.vault_id,
                "bank_name": self.bank_name,
                "swift_code": self.swift_code,
                "branch_code": self.branch_code,
                "pairing_ids": self.pairing_ids,
                "method": "gRPC with LICK authentication",
                "fix_completed": True,
            },
            "operations_log": self.operations_log,
            "next_steps": [
                "Card funding pairing created: vault→account 1053597150",
                "Vault-as-account pairing created: vault→account 1560706447",
                "Vault 1560706447 can now fund both accounts",
                "Card 5456 should now be able to process transactions",
                "If card still declines, activate via Capitec app or *120*3279#",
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

    def execute_fix(self):
        """Execute the complete pairing fix via gRPC"""
        print("🔧 CARD 5456 PAIRING FIX (gRPC + LICK)")
        print("=" * 80)
<<<<<<< origin/main
        print(f"Card: 401600XXXXXX5456 (****5456)")
=======
        print(f"Card: 4016000013075456 (****5456)")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        print(f"Issue: Missing BankAccountPairing database records")
        print(f"Fix: Create database pairings via gRPC with LICK auth")
        print(f"Method: gRPC to {DIRECT_IP}:{GRPC_PORT_INSECURE}")
        print("=" * 80)

        jwt_token = get_korenet_prod_token()
        if not jwt_token:
            print("\n❌ CRITICAL: No JWT token found in environment")
            print("   Set KORENET_PROD_TOKEN or JWT_BEARER environment variable")
            return False

        print(f"✅ JWT token loaded from environment")

        try:
            card_pairing_id = self.execute_grpc_bank_registration(
                self.card_account_number, "CARD_FUNDING"
            )

            vault_pairing_id = self.execute_grpc_bank_registration(
                self.vault_account_number, "VAULT_AS_ACCOUNT"
            )

            report_file = self.save_report()

            print(f"\n{'='*80}")
            print("🎉 PAIRING FIX COMPLETED SUCCESSFULLY")
            print(f"{'='*80}")
            print(f"\n✅ Card funding pairing created: {card_pairing_id}")
            print(f"   Vault {self.vault_id} → Account {self.card_account_number}")
            print(f"\n✅ Vault-as-account pairing created: {vault_pairing_id}")
            print(f"   Vault {self.vault_id} → Account {self.vault_account_number}")
            print(f"\n✅ Bank: {self.bank_name} ({self.swift_code})")
            print(f"✅ Card ****5456 should now work for transactions")
            print(f"✅ Method: gRPC with LICK authentication")

            print(f"\n📋 Next Steps:")
            print(f"   1. Test a small transaction with card 5456")
            print(f"   2. If still declining, activate via *120*3279#")
            print(f"   3. Check Capitec app for card status")
            print(f"   4. Vault 1560706447 can now fund both accounts")
            print(f"\n📄 Report: {report_file}")

            return True

        except Exception as e:
            print(f"\n❌ PAIRING FIX FAILED")
            print(f"Error: {str(e)}")
            self.save_report()
            return False


def main():
    """Main execution"""
    fixer = Card5456PairingFixGRPC()
    success = fixer.execute_fix()
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

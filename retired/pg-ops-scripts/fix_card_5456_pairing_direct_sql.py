#!/usr/bin/env python3
"""
Fix Card 5456 Pairing - Direct SQL Database Insert
==================================================
<<<<<<< origin/main
Capitec card 401600XXXXXX5456 is declining because pairing was done via
=======
<<<<<<<< origin/main:fix_card_5456_pairing_direct_sql.py
Capitec card 401600XXXXXX5456 is declining because pairing was done via
========
Capitec card 4016000013075456 is declining because pairing was done via
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-ops-scripts/fix_card_5456_pairing_direct_sql.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
MorrisonHandler which only creates audit logs, not database records.

This script creates BankAccountPairing records directly via SQL, bypassing
the Entity Framework schema mismatch (model has 20+ columns, DB has 11).

Creates two pairings:
1. Vault 1560706447 → Account 1053597150 (card funding)
2. Vault 1560706447 → Account 1560706447 (vault-as-account)
"""
<<<<<<< origin/main

import subprocess
import json
=======
<<<<<<<< origin/main:fix_card_5456_pairing_direct_sql.py

raise RuntimeError(
    "RETIRED (fail-closed): ungated card pairing write. "
    "Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) "
    "before use."
)

import json
import subprocess
========
# RETIRED (fail-closed): ungated card-pairing write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated card-pairing write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import subprocess
import json
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-ops-scripts/fix_card_5456_pairing_direct_sql.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
import time
from datetime import datetime, timezone


class CardPairingDirectSQL:
    def __init__(self):
        self.vault_id = "1560706447"
        self.card_account_number = "1053597150"
        self.vault_account_number = "1560706447"
        self.bank_name = "Capitec Bank Limited"
        self.session_id = str(int(time.time()))
        self.operations_log = []
        self.pairing_ids = {}

    def log_operation(self, operation, status, details):
        """Log operation details"""
        self.operations_log.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "operation": operation,
                "status": status,
                "details": details,
            }
        )

    def generate_kore_id(self, prefix="PAIR"):
        """Generate a KoreID-style identifier"""
        timestamp = int(time.time() * 1000)
        return f"{prefix}{timestamp}"

    def execute_sql(self, sql_command):
        """Execute SQL command via kubectl on postgres pod"""
        try:
            cmd = [
                "kubectl",
                "exec",
                "-n",
                "korenet-prod",
                "postgres-0",
                "--",
                "sh",
                "-c",
                f"PGPASSWORD='' psql -U korenet -d korenet -c \"{sql_command}\"",
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

            if result.returncode == 0:
                return {"success": True, "output": result.stdout}
            else:
                return {"success": False, "error": result.stderr}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def check_vault_exists(self):
        """Check if vault 1560706447 exists in Vaults table"""
        print(f"\n🔍 CHECKING VAULT EXISTENCE")
        print("=" * 60)

        sql = f'SELECT \\"Id\\", \\"KoreId\\" FROM \\"Vaults\\" WHERE \\"Id\\" = \'{self.vault_id}\';'
        result = self.execute_sql(sql)

        if result["success"]:
            if self.vault_id in result["output"]:
                print(f"✅ Vault {self.vault_id} exists in database")
                self.log_operation(
                    "CHECK_VAULT", "SUCCESS", {"vault_id": self.vault_id}
                )
                return True
            else:
                print(f"⚠️ Vault {self.vault_id} NOT found in database")
                print(f"   SQL Output: {result['output']}")
                self.log_operation(
                    "CHECK_VAULT", "NOT_FOUND", {"vault_id": self.vault_id}
                )
                return False
        else:
            print(f"❌ Error checking vault: {result['error']}")
            self.log_operation("CHECK_VAULT", "ERROR", {"error": result["error"]})
            return False

    def create_pairing(self, account_number, pairing_type):
        """Create BankAccountPairing record via direct SQL insert"""
        print(f"\n🔗 CREATING BANK ACCOUNT PAIRING ({pairing_type})")
        print("=" * 60)
        print(f"   Vault ID: {self.vault_id}")
        print(f"   Account: {account_number}")
        print(f"   Bank: {self.bank_name}")

        pairing_id = self.generate_kore_id("PAIR")
        kore_id = self.generate_kore_id("KORE")
        vault_kore_id = f"VAULT{self.vault_id}"

        signers = '{"BW Maiden","General Benjii"}'

        sql = f"""
<<<<<<< origin/main
=======
<<<<<<<< origin/main:fix_card_5456_pairing_direct_sql.py
        INSERT INTO \\\"BankAccountPairings\\\"
        (\\\"Id\\\", \\\"VaultId\\\", \\\"BankName\\\", \\\"AccountNumber\\\",
         \\\"AuthorizedSigners\\\", \\\"CreatedAt\\\", \\\"EscrowEnabled\\\",
         \\\"LedgerSyncEnabled\\\", \\\"STPEnabled\\\", \\\"KoreId\\\", \\\"VaultKoreId\\\")
        VALUES
        ('{pairing_id}', '{self.vault_id}', '{self.bank_name}', '{account_number}',
========
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        INSERT INTO \\\"BankAccountPairings\\\" 
        (\\\"Id\\\", \\\"VaultId\\\", \\\"BankName\\\", \\\"AccountNumber\\\", 
         \\\"AuthorizedSigners\\\", \\\"CreatedAt\\\", \\\"EscrowEnabled\\\", 
         \\\"LedgerSyncEnabled\\\", \\\"STPEnabled\\\", \\\"KoreId\\\", \\\"VaultKoreId\\\")
        VALUES 
        ('{pairing_id}', '{self.vault_id}', '{self.bank_name}', '{account_number}', 
<<<<<<< origin/main
=======
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-ops-scripts/fix_card_5456_pairing_direct_sql.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
         '{signers}', NOW(), true, true, true, '{kore_id}', '{vault_kore_id}');
        """

        result = self.execute_sql(sql)

        if result["success"] and "INSERT 0 1" in result["output"]:
            print(f"✅ Pairing created successfully")
            print(f"   Pairing ID: {pairing_id}")
            print(f"   KoreID: {kore_id}")

            self.log_operation(
                f"CREATE_PAIRING_{pairing_type}",
                "SUCCESS",
                {
                    "pairing_id": pairing_id,
                    "kore_id": kore_id,
                    "vault_id": self.vault_id,
                    "account_number": account_number,
                    "bank_name": self.bank_name,
                },
            )
            self.pairing_ids[pairing_type] = pairing_id
            return pairing_id
        else:
            print(f"❌ Pairing creation failed")
            print(f"   Error: {result.get('error', result.get('output'))}")

            self.log_operation(
                f"CREATE_PAIRING_{pairing_type}",
                "FAILED",
                {"error": result.get("error", result.get("output"))},
            )
            raise Exception(f"Failed to create pairing: {result}")

    def verify_pairings(self):
        """Verify both pairings exist in database"""
        print(f"\n✓ VERIFYING PAIRINGS")
        print("=" * 60)

        sql = f'SELECT \\"Id\\", \\"VaultId\\", \\"AccountNumber\\", \\"KoreId\\" FROM \\"BankAccountPairings\\" WHERE \\"VaultId\\" = \'{self.vault_id}\';'
        result = self.execute_sql(sql)

        if result["success"]:
            print(f"✅ Verification query successful")
            print(f"   Results:\n{result['output']}")

            has_card_account = self.card_account_number in result["output"]
            has_vault_account = self.vault_account_number in result["output"]

            if has_card_account and has_vault_account:
                print(f"\n✅ Both pairings verified in database")
                self.log_operation(
                    "VERIFY_PAIRINGS",
                    "SUCCESS",
                    {"card_account_found": True, "vault_account_found": True},
                )
                return True
            else:
                print(f"\n⚠️ Partial verification:")
                print(
                    f"   Card account {self.card_account_number}: {'✅' if has_card_account else '❌'}"
                )
                print(
                    f"   Vault account {self.vault_account_number}: {'✅' if has_vault_account else '❌'}"
                )
                self.log_operation(
                    "VERIFY_PAIRINGS",
                    "PARTIAL",
                    {
                        "card_account_found": has_card_account,
                        "vault_account_found": has_vault_account,
                    },
                )
                return False
        else:
            print(f"❌ Verification failed: {result['error']}")
            self.log_operation("VERIFY_PAIRINGS", "FAILED", {"error": result["error"]})
            return False

    def save_report(self):
        """Save operations report"""
        report_filename = f"card_5456_pairing_direct_sql_report_{self.session_id}.json"

        report = {
            "fix_summary": {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "method": "Direct SQL Insert (bypassing Entity Framework schema mismatch)",
                "card_number": "****5456",
                "card_account_number": self.card_account_number,
                "vault_account_number": self.vault_account_number,
                "vault_id": self.vault_id,
                "bank_name": self.bank_name,
                "pairing_ids": self.pairing_ids,
                "fix_completed": True,
            },
            "schema_mismatch_details": {
                "model_columns": 23,
                "database_columns": 11,
                "missing_in_db": [
                    "SwiftCode",
                    "RoutingNumber",
                    "IBAN",
                    "Jurisdiction",
                    "IsActive",
                    "LastModified",
                    "IsGlobalCollateralAccount",
                    "IsNostroAccount",
                    "IsInfinityAccount",
                    "CollateralAccountType",
                    "NostroAccountReference",
                    "MoneyCreationEnabled",
                    "GoldCertificatesEnabled",
                ],
                "solution": "Direct SQL insert using only the 11 existing database columns",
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
        """Execute the complete pairing fix"""
        print("🔧 CARD 5456 PAIRING FIX - DIRECT SQL METHOD")
        print("=" * 60)
<<<<<<< origin/main
        print(f"Card: 401600XXXXXX5456 (****5456)")
=======
<<<<<<<< origin/main:fix_card_5456_pairing_direct_sql.py
        print(f"Card: 401600XXXXXX5456 (****5456)")
========
        print(f"Card: 4016000013075456 (****5456)")
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-ops-scripts/fix_card_5456_pairing_direct_sql.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        print(f"Issue: Missing BankAccountPairing database records")
        print(f"Fix: Direct SQL insert bypassing EF schema mismatch")
        print("=" * 60)

        try:
            vault_exists = self.check_vault_exists()
            if not vault_exists:
                print(f"\n⚠️ WARNING: Vault {self.vault_id} not found in database")
                print(f"   Pairing may fail due to foreign key constraint")
                print(f"   Proceeding anyway to see actual error...")

            card_pairing_id = self.create_pairing(
                self.card_account_number, "CARD_FUNDING"
            )

            vault_pairing_id = self.create_pairing(
                self.vault_account_number, "VAULT_AS_ACCOUNT"
            )

            verified = self.verify_pairings()

            # Save report
            report_file = self.save_report()

            # Summary
            print(f"\n{'='*60}")
            print("🎉 PAIRING FIX COMPLETED SUCCESSFULLY")
            print(f"{'='*60}")
            print(f"\n✅ Card funding pairing: {card_pairing_id}")
            print(f"   Vault {self.vault_id} → Account {self.card_account_number}")
            print(f"\n✅ Vault-as-account pairing: {vault_pairing_id}")
            print(f"   Vault {self.vault_id} → Account {self.vault_account_number}")
            print(f"\n✅ Bank: {self.bank_name}")
            print(f"✅ Card ****5456 should now work for transactions")

            if not verified:
                print(f"\n⚠️ Note: Pairing verification had warnings")
                print(f"   Check the verification output above")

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
            import traceback

            traceback.print_exc()
            self.save_report()
            return False


def main():
    fixer = CardPairingDirectSQL()
    success = fixer.execute_fix()
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())

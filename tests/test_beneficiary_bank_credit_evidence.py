import json
import tempfile
import unittest
from pathlib import Path

from korenet_infrastructure.sovereign.beneficiary_bank_reconciliation import (
    reconcile_beneficiary_bank_credit,
    reconcile_from_last_run,
)


class BeneficiaryBankCreditEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.payment = {
            "amount": "100.00",
            "currency": "ZAR",
            "status": "SETTLED",
            "bankAck": "ACCEPTED",
        }

    def test_settlement_and_transport_ack_do_not_imply_beneficiary_credit(self):
        row = reconcile_beneficiary_bank_credit(payment_record=self.payment)
        self.assertEqual(row["status"], "BANK_CREDIT_UNVERIFIED")
        self.assertEqual(row["koreNetSettlementStatus"], "SETTLED")
        self.assertEqual(row["bankAck"], "ACCEPTED")
        self.assertEqual(row["beneficiaryBankCredit"], 0)
        self.assertEqual(row["outstandingBalance"], 100)
        self.assertEqual(row["availableM1"], 100)

    def test_uncorrelated_statement_total_does_not_trigger_full_credit_fallback(self):
        row = reconcile_beneficiary_bank_credit(
            payment_record=self.payment,
            mt950_doc={"creditTotal": "100.00"},
        )
        self.assertEqual(row["status"], "BANK_CREDIT_UNVERIFIED")
        self.assertEqual(row["beneficiaryBankCredit"], 0)

    def test_legacy_settled_summary_does_not_count_as_bank_credit(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / "last-run.json"
            path.write_text(
                json.dumps(
                    {
                        "4_employee_payment_summary": [
                            dict(self.payment, beneficiary_id="fixture")
                        ],
                    }
                ),
                encoding="utf-8",
            )
            summary = reconcile_from_last_run(path)

        self.assertEqual(summary["unverifiedBankCreditCount"], 1)
        self.assertEqual(summary["fullBankCreditCount"], 0)
        self.assertEqual(summary["totalBeneficiaryBankCredit"], 0)
        self.assertEqual(summary["totalOutstanding"], 100)

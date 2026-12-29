"""Synthetic observer and certificate inputs only."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_korenation_paypack_and_finality_cert import (
    _reference_rows,
    generate_finality_certificate_pdf,
)


class CertificateReferences(unittest.TestCase):
    def setUp(self):
        self.operation = "ASTL-202610162319350000-1234abcd"
        self.tx = dict(
            kore_id="12345678-0000-4000-a000-000000000001",
            settlement_row_id="12345678-0000-4000-a000-000000000002",
            currency="ZAR",
            amount="17.00",
            run_id="run-test",
            uetr=None,
        )
        self.status = dict(
            success=True,
            found=True,
            koreId=self.tx["kore_id"],
            paymentId=self.tx["settlement_row_id"],
            amount="17",
            currency="ZAR",
            operationId=self.operation,
            operationIdSource="LINKED_ATOMIC_SETTLEMENT",
            rail="DLT",
            uetr=None,
            uetrSource="UNRECORDED",
            displayReference={"label": "Operations ID", "value": self.operation},
        )

    def test_internal_reference_is_first_and_wire_field_stays_empty(self):
        self.assertEqual(
            _reference_rows(self.tx, self.status),
            [["Operations ID", self.operation], ["UETR", "Not recorded"]],
        )
        self.assertIsNone(self.tx["uetr"])

    def test_swift_and_unknown_keep_operation_separately(self):
        for rail in ("SWIFT", None, "UNKNOWN"):
            self.assertEqual(
                _reference_rows(self.tx, dict(self.status, rail=rail)),
                [["UETR", "Unverified"], ["Operations ID", self.operation]],
            )

    def test_real_uetr_precedes_operation_on_all_rails(self):
        uetr = "12345678-0000-4000-a000-000000000003"
        for rail in ("SWIFT", "DLT"):
            status = dict(self.status, uetr=uetr, uetrSource="PAYMENT", rail=rail)
            self.assertEqual(
                _reference_rows(self.tx, status),
                [["UETR", uetr], ["Operations ID", self.operation]],
            )

    def test_no_run_or_tracking_substitution(self):
        self.assertEqual(
            _reference_rows(dict(self.tx, operation_id=self.operation), None)[1][1],
            "Unverified",
        )
        for field in ("tracking_id", "run_id", "exec_id", "correlation_id"):
            tx = dict(self.tx, **{field: self.operation})
            self.assertEqual(_reference_rows(tx, self.status)[1][1], "Unverified")
        with self.assertRaises(ValueError):
            _reference_rows(dict(self.tx, uetr=self.tx["kore_id"]), None)

    def test_different_payment_or_uetr_refused(self):
        for key in ("koreId", "paymentId", "amount", "currency"):
            with self.assertRaises(ValueError):
                _reference_rows(self.tx, dict(self.status, **{key: "18"}))
        with self.assertRaises(ValueError):
            _reference_rows(
                dict(self.tx, uetr="12345678-0000-4000-a000-000000000003"), self.status
            )

    def test_render(self):
        tx = dict(
            self.tx,
            **dict.fromkeys(
                (
                    "runbook_id",
                    "certificate_id",
                    "exec_id",
                    "correlation_id",
                    "settlement_time_utc",
                    "blockchain_anchor",
                    "finality_hash",
                    "originator_name",
                    "originator_bank",
                    "beneficiary_name",
                    "beneficiary_bank",
                    "beneficiary_account",
                    "beneficiary_account_type",
                    "formatted_amount",
                ),
                "TEST",
            ),
        )
        with tempfile.TemporaryDirectory() as folder:
            pdf = generate_finality_certificate_pdf(
                tx, Path(folder), payment_status=self.status
            )
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()

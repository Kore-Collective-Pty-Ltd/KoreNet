import unittest
from dataclasses import replace

from Scripts.usettl_escrow_lifecycle_shadow import ShadowPayment, Stage, SyntheticHold


class EscrowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.payment = ShadowPayment("synthetic-test", 1000000000000, "ZAR")
        self.bank = SyntheticHold(
            "mock-bank", "synthetic-bank", self.payment.reference,
            self.payment.amount_minor, "ZAR", True, 10, 100,
        )
        self.token = replace(
            self.bank, source="mock-chain", evidence_id="synthetic-chain"
        )

    def locked(self):
        return self.payment.observe_holds(self.bank, self.token, now=20)

    def advance(self, *events):
        p = self.locked()
        for event in events:
            p = p.observe(event, now=20)
        return p

    def test_happy_path(self):
        p = self.advance(
            "mock_conditional_record", "mock_external_acceptance",
            "mock_authorized_delivery", "mock_independent_credit_and_repayment",
        )
        self.assertEqual(p.stage, Stage.RECONCILED)
        self.assertFalse(p.production_enabled)

    def test_no_acceptance_bypass(self):
        with self.assertRaises(ValueError):
            self.locked().observe("mock_authorized_delivery", now=20)

    def test_timeout_before_delivery(self):
        self.assertEqual(
            self.locked().observe("timeout", now=100).stage, Stage.CANCEL_PENDING
        )

    def test_timeout_after_delivery(self):
        p = self.advance(
            "mock_conditional_record", "mock_external_acceptance",
            "mock_authorized_delivery",
        )
        self.assertEqual(p.observe("timeout", now=100).stage, Stage.RECOVERY)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.locked().observe_holds(self.bank, self.token, now=20)

    def test_live_reference_rejected(self):
        with self.assertRaises(ValueError):
            ShadowPayment("live", 1, "ZAR")

    def test_single_hold_rejected(self):
        with self.assertRaises(ValueError):
            self.payment.observe_holds(self.bank, None, now=20)

    def test_amount_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            self.payment.observe_holds(
                self.bank, replace(self.token, amount_minor=1), now=20
            )

    def test_currency_and_reference_mismatch_rejected(self):
        for token in (
            replace(self.token, currency="USD"),
            replace(self.token, reference="synthetic-other"),
        ):
            with self.assertRaises(ValueError):
                self.payment.observe_holds(self.bank, token, now=20)

    def test_hold_must_be_restricted(self):
        with self.assertRaises(ValueError):
            self.payment.observe_holds(
                replace(self.bank, restricted=False), self.token, now=20
            )

    def test_stale_and_future_hold_rejected(self):
        for now in (9, 100):
            with self.assertRaises(ValueError):
                self.payment.observe_holds(self.bank, self.token, now=now)

    def test_expiry_blocks_conditional_record(self):
        with self.assertRaises(ValueError):
            self.locked().observe("mock_conditional_record", now=100)

    def test_same_evidence_rejected(self):
        with self.assertRaises(ValueError):
            self.payment.observe_holds(
                self.bank, replace(self.token, evidence_id=self.bank.evidence_id),
                now=20,
            )

    def test_no_double_count(self):
        self.assertEqual(
            self.locked().represented_value_minor, self.payment.amount_minor
        )

    def test_noninteger_amount_rejected(self):
        with self.assertRaises(ValueError):
            ShadowPayment("synthetic-x", 1.0, "ZAR")

    def test_legacy_single_event_cannot_lock(self):
        with self.assertRaises(ValueError):
            self.payment.observe("mock_escrow_verified", now=20)


if __name__ == "__main__":
    unittest.main()

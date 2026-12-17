import unittest
from Scripts.usettl_escrow_lifecycle_shadow import ShadowPayment, Stage

class EscrowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.payment = ShadowPayment("synthetic-test", 1000000000000, "ZAR")

    def test_happy_path(self):
        p = self.payment
        for event in ("mock_escrow_verified", "mock_conditional_record", "mock_external_acceptance", "mock_authorized_delivery", "mock_independent_credit_and_repayment"):
            p = p.observe(event)
        self.assertEqual(p.stage, Stage.RECONCILED)
        self.assertFalse(p.production_enabled)

    def test_no_acceptance_bypass(self):
        with self.assertRaises(ValueError):
            self.payment.observe("mock_authorized_delivery")

    def test_timeout_before_delivery(self):
        self.assertEqual(self.payment.observe("timeout").stage, Stage.CANCEL_PENDING)

    def test_timeout_after_delivery(self):
        p = self.payment
        for event in ("mock_escrow_verified", "mock_conditional_record", "mock_external_acceptance", "mock_authorized_delivery"):
            p = p.observe(event)
        self.assertEqual(p.observe("timeout").stage, Stage.RECOVERY)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.payment.observe("mock_escrow_verified").observe("mock_escrow_verified")

    def test_live_reference_rejected(self):
        with self.assertRaises(ValueError):
            ShadowPayment("live", 1, "ZAR")

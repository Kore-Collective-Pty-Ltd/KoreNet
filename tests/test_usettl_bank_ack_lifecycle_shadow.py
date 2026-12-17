import unittest
from dataclasses import replace

from Scripts.usettl_bank_ack_lifecycle_shadow import (
    BankFirstShadow,
    Stage,
    SyntheticObservation,
)


class BankFirstShadowTests(unittest.TestCase):
    def setUp(self):
        self.payment = BankFirstShadow(
            "synthetic-payment", "synthetic-customer", 10000, "ZAR", 100
        )
        self.events = [
            ("mock_source_reservation", "mock-source"),
            ("mock_authorization", "mock-governance"),
            ("mock_rail_submission", "mock-rail"),
            ("mock_destination_incoming", "mock-destination-bank"),
            ("mock_bank_ack", "mock-destination-bank"),
            ("mock_customer_credit", "mock-destination-bank"),
            ("mock_customer_available", "mock-destination-bank"),
            ("mock_reconciliation", "mock-reconciliation"),
        ]

    def event(self, index):
        kind, source = self.events[index]
        return SyntheticObservation(
            kind, source, f"synthetic-evidence-{index}",
            self.payment.reference, self.payment.account_ref,
            10000, "ZAR", 10 + index,
        )

    def advance(self, count):
        payment = self.payment
        for index in range(count):
            payment = payment.observe(self.event(index), now=20)
        return payment

    def test_bank_ack_wait_after_destination_incoming(self):
        self.assertEqual(self.advance(3).stage, Stage.BANK_DELIVERY_PENDING)
        self.assertEqual(self.advance(4).stage, Stage.AWAIT_BANK_ACK)

    def test_full_bank_only_lifecycle(self):
        result = self.advance(8)
        self.assertEqual(result.stage, Stage.RECONCILED)
        self.assertFalse(result.production_enabled)

    def test_bank_ack_not_required_before_rail_submission(self):
        self.assertEqual(self.advance(3).stage, Stage.BANK_DELIVERY_PENDING)

    def test_rail_submission_requires_authorization(self):
        with self.assertRaises(ValueError):
            self.advance(1).observe(self.event(2), now=20)

    def test_rail_transport_cannot_satisfy_bank_ack(self):
        with self.assertRaises(ValueError):
            self.advance(4).observe(
                replace(self.event(4), source="mock-rail"), now=20
            )

    def test_ack_requires_destination_observation(self):
        with self.assertRaises(ValueError):
            self.advance(3).observe(self.event(4), now=20)

    def test_ack_not_finality_or_availability(self):
        self.assertEqual(self.advance(5).stage, Stage.BANK_ACKNOWLEDGED)
        self.assertEqual(self.advance(6).stage, Stage.CREDIT_OBSERVED)
        self.assertEqual(self.advance(7).stage, Stage.AVAILABILITY_OBSERVED)
        with self.assertRaises(ValueError):
            self.advance(5).observe(self.event(7), now=20)

    def test_destination_account_amount_currency_and_ref_match(self):
        for event in (
            replace(self.event(3), account_ref="synthetic-other"),
            replace(self.event(3), amount_minor=1),
            replace(self.event(3), currency="USD"),
            replace(self.event(3), reference="synthetic-other"),
        ):
            with self.subTest(event=event):
                with self.assertRaises(ValueError):
                    self.advance(3).observe(event, now=20)

    def test_duplicate_evidence_rejected(self):
        with self.assertRaises(ValueError):
            self.advance(4).observe(
                replace(self.event(4), evidence_id=self.event(3).evidence_id),
                now=20,
            )

    def test_expired_reservation_blocks_submission(self):
        with self.assertRaises(ValueError):
            self.advance(2).observe(self.event(2), now=100)

    def test_late_incoming_is_not_discarded_after_dispatch(self):
        self.assertEqual(
            self.advance(3).observe(self.event(3), now=101).stage,
            Stage.AWAIT_BANK_ACK,
        )

    def test_timeout_before_and_after_submission(self):
        self.assertEqual(self.advance(2).timeout(now=100).stage, Stage.CANCEL_PENDING)
        for count in range(3, 8):
            self.assertEqual(
                self.advance(count).timeout(now=100).stage,
                Stage.RECONCILIATION_REQUIRED,
            )

    def test_live_identifier_rejected(self):
        with self.assertRaises(ValueError):
            replace(self.payment, account_ref="live-customer")

    def test_token_event_rejected(self):
        with self.assertRaises(ValueError):
            self.payment.observe(
                replace(self.event(0), kind="mock_token_escrow"), now=20
            )

    def test_future_evidence_rejected(self):
        with self.assertRaises(ValueError):
            self.advance(3).observe(
                replace(self.event(3), observed_at=21), now=20
            )


if __name__ == "__main__":
    unittest.main()

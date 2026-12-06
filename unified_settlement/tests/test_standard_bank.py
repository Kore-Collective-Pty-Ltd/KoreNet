import hmac
import json
import sys
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_engine_acceptance import PACS008_XML, _engine

from unified_settlement.engine import InMemoryKoreLedger, SettlementInstruction
from unified_settlement.orchestrator import UnifiedSettlementOrchestrator
from unified_settlement.registries import BankRoot, BankRootRegistry
from unified_settlement.spec import load_spec
from unified_settlement.standard_bank import (
    BANK_BIC,
    ROUTES,
    SqliteSubmissionJournal,
    StandardBankPilot,
)


class TestBankEvidence:
    @staticmethod
    def _signature(payload):
        body = {k: v for k, v in payload.items() if k != "evidence_hash"}
        return hmac.new(
            b"test-key", json.dumps(body, sort_keys=True).encode(), sha256
        ).hexdigest()

    def sign(self, **payload):
        payload["source"] = "standard-bank-test"
        payload["evidence_hash"] = self._signature(payload)
        return payload

    def authenticate(self, source, payload):
        return source == "standard-bank-test" and self.verify_evidence_hash(payload)

    def verify_evidence_hash(self, payload):
        return hmac.compare_digest(
            payload.get("evidence_hash", ""), self._signature(payload)
        )


class BankAdapter:
    def __init__(self, evidence):
        self.evidence = evidence
        self.sent = []
        self.timeout = False
        self.trial_passed = False
        self.status = "BOOKED"

    @staticmethod
    def terms(payment):
        return dict(
            bank_bic=BANK_BIC,
            route=payment.route,
            reference=payment.reference,
            debit_account=payment.debit_account,
            beneficiary_account=payment.beneficiary_account,
            amount=str(payment.amount),
            currency=payment.currency,
        )

    def approval(self, payment):
        return self.evidence.sign(
            **self.terms(payment),
            purpose=payment.purpose,
            approved=True,
            transaction_limit="10000000.00",
            mandate_id="bank-mandate",
            expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            trial_reference="TRIAL-PASSED" if self.trial_passed else "",
            trial_status="AVAILABLE" if self.trial_passed else "BOOKED",
            trial_amount="7777.77",
            trial_route=payment.route,
            trial_debit_account=payment.debit_account,
        )

    def submit(self, payment):
        self.sent.append(payment)
        if self.timeout:
            raise TimeoutError()

    def availability(self, payment):
        return self.evidence.sign(
            **self.terms(payment),
            availability_status=self.status,
            booking_reference="CREDIT-1",
            debit_reference="DEBIT-1",
            settlement_reference="CREDIT-1",
            source_authentication="BANK",
            amount_match=True,
            currency_match=True,
            beneficiary_match=True,
            value_date_match=True,
            finality_or_value_date_match=True,
            timestamp="2026-11-16T06:00:00Z",
        )


class StandardBankTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "journal.sqlite"
        self.evidence = TestBankEvidence()
        self.adapters = {route: BankAdapter(self.evidence) for route in ROUTES}
        self.first, self.second, self.third = sorted(ROUTES)

    def engine(self, flags=ROUTES, real_funds=True):
        return _engine(
            bank_registry=BankRootRegistry(
                [
                    BankRoot(
                        bank_bic=BANK_BIC,
                        bank_name="Standard Bank",
                        identity_verified=True,
                        network_eligible=True,
                        route_verified=True,
                        compliance_approved=True,
                        routing_enabled=True,
                        jurisdiction="ZA",
                        account_verified_ids=["TOKENIZED-ACC-42"],
                    ),
                ]
            ),
            spec=load_spec().with_overrides(
                {
                    "scope": {
                        "productionActivation": True,
                        "realFundsAllowedUntilApproved": real_funds,
                    },
                    "paymentSubmission": {"enabled": True},
                    "standardBankOnUs": {"routes": dict.fromkeys(flags, True)},
                }
            ),
            evidence_verifier=self.evidence,
            ledger=InMemoryKoreLedger(),
            standard_bank_pilot=StandardBankPilot(
                self.adapters,
                SqliteSubmissionJournal(self.path),
                bank_evidence_source="standard-bank-test",
            ),
        )

    def run_payment(
        self,
        engine,
        route,
        amount="7777.77",
        purpose="TRIAL",
        ref="E2E-001",
        payment_id=None,
    ):
        xml = (
            PACS008_XML.replace("USD", "ZAR")
            .replace("100.00", amount)
            .replace("DEUTDEFF", BANK_BIC)
            .replace("SBNKZAJJ", BANK_BIC)
            .replace(
                "<DbtrAgt>",
                "<DbtrAcct><Id><Othr><Id>DEBIT-ACCT</Id></Othr></Id></DbtrAcct><DbtrAgt>",
            )
            .replace("E2E-001", ref)
        )
        instruction = SettlementInstruction(
            origin="ISO20022",
            payload=xml,
            standard_bank_route=route,
            standard_bank_purpose=purpose,
        )
        if payment_id:
            instruction.payment_id = payment_id
        return UnifiedSettlementOrchestrator(engine).orchestrate(
            instruction, maker="maker", checker="checker", submit=True
        )

    def test_all_routes_use_only_the_selected_adapter(self):
        for i, route in enumerate(sorted(ROUTES)):
            report = self.run_payment(self.engine(), route, ref=f"E2E-{i}")
            self.assertEqual(report.state, "SETTLEMENT_PENDING", report.to_dict())
            self.assertEqual(self.adapters[route].sent[0].route, route)
        self.assertEqual(sum(len(a.sent) for a in self.adapters.values()), 3)

    def test_disabled_route_and_production_gate(self):
        self.assertEqual(
            self.run_payment(self.engine(flags=[]), self.first).error_code,
            "STANDARD_BANK_ROUTE_DISABLED",
        )
        self.assertEqual(
            self.run_payment(self.engine(real_funds=False), self.first).error_code,
            "STANDARD_BANK_REAL_FUNDS_DISABLED",
        )
        self.assertEqual(len(self.adapters[self.first].sent), 0)

    def test_payroll_requires_trial_and_caps_amount(self):
        self.assertEqual(
            self.run_payment(
                self.engine(), self.first, "10000000.00", "PAYROLL"
            ).error_code,
            "STANDARD_BANK_TRIAL_UNVERIFIED",
        )
        self.adapters[self.first].trial_passed = True
        self.assertEqual(
            self.run_payment(
                self.engine(), self.first, "10000000.01", "PAYROLL"
            ).error_code,
            "STANDARD_BANK_AMOUNT_INVALID",
        )
        self.assertEqual(
            self.run_payment(self.engine(), self.first, "10000000.00", "PAYROLL").state,
            "SETTLEMENT_PENDING",
        )

    def test_timeout_allows_lookup_but_never_a_second_handoff_or_fallback(self):
        self.adapters[self.first].timeout = True
        first = self.run_payment(self.engine(), self.first)
        self.assertEqual(first.state, "SETTLEMENT_PENDING")
        retry = self.run_payment(self.engine(), self.first)
        self.assertEqual(retry.state, "SETTLEMENT_PENDING")
        other = self.run_payment(self.engine(), self.second)
        self.assertEqual(other.error_code, "STANDARD_BANK_DUPLICATE_SUBMISSION")
        self.assertEqual(len(self.adapters[self.first].sent), 1)
        self.assertEqual(len(self.adapters[self.second].sent), 0)

    def test_bank_availability_and_reconciliation_are_both_required(self):
        engine = self.engine()
        report = self.run_payment(engine, self.first)
        pid = report.payment_id
        self.assertFalse(engine.reconcile(pid).settled)
        self.assertEqual(
            engine.record_dlt_settlement_evidence(pid, {}).error_code,
            "STANDARD_BANK_BANK_EVIDENCE_REQUIRED",
        )
        self.assertEqual(
            engine.refresh_standard_bank_availability(pid).state, "SETTLEMENT_PENDING"
        )
        self.adapters[self.first].status = "AVAILABLE"
        result = engine.refresh_standard_bank_availability(pid)
        self.assertEqual(result.state, "RECONCILIATION_PENDING", result)
        engine.ledger.record_entry(
            dict(
                payment_id=pid,
                amount="7777.77",
                currency="ZAR",
                beneficiary_endpoint_token="TOKENIZED-ACC-42",
                debit_account="DEBIT-ACCT",
                external_reference="CREDIT-1",
            )
        )
        self.assertTrue(engine.reconcile(pid).settled)

    def _available(self, engine, route):
        pid = self.run_payment(engine, route).payment_id
        self.adapters[route].status = "AVAILABLE"
        self.assertEqual(
            engine.refresh_standard_bank_availability(pid).state,
            "RECONCILIATION_PENDING",
        )
        return pid

    def _ledger_entry(self, pid, **overrides):
        return dict(
            dict(
                payment_id=pid,
                amount="7777.77",
                currency="ZAR",
                beneficiary_endpoint_token="TOKENIZED-ACC-42",
                debit_account="DEBIT-ACCT",
                external_reference="CREDIT-1",
            ),
            **overrides,
        )

    def test_reconciliation_retries_after_late_ledger_entry(self):
        engine = self.engine()
        pid = self._available(engine, self.first)
        self.assertEqual(engine.reconcile(pid).state, "REVIEW")
        self.assertEqual(engine.error_router.emitted[-1].category, "SETTLEMENT")
        engine.ledger.record_entry(self._ledger_entry(pid))
        self.assertTrue(engine.reconcile(pid).settled)

    def test_reconciliation_mismatch_routes_to_settlement(self):
        engine = self.engine()
        pid = self._available(engine, self.first)
        engine.ledger.record_entry(self._ledger_entry(pid, external_reference="OTHER"))
        self.assertEqual(engine.reconcile(pid).state, "REVIEW")
        event = engine.error_router.emitted[-1]
        self.assertEqual(
            (event.error_code, event.category, event.rule),
            (
                "STANDARD_BANK_RECONCILIATION_MISMATCH",
                "SETTLEMENT",
                "BLOCK_IF_RECONCILIATION_FAILS",
            ),
        )

    def test_unverified_root_routes_to_settlement(self):
        engine = self.engine()
        engine.bank_registry = BankRootRegistry([])
        self.run_payment(engine, self.first)
        event = engine.error_router.emitted[-1]
        self.assertEqual(
            (event.error_code, event.category),
            ("STANDARD_BANK_ROOT_UNVERIFIED", "SETTLEMENT"),
        )

    def test_transport_failures_emit_errors_and_stay_pending(self):
        self.adapters[self.first].timeout = True
        engine = self.engine()
        report = self.run_payment(engine, self.first)
        self.assertEqual(report.state, "SETTLEMENT_PENDING")
        event = engine.error_router.emitted[-1]
        self.assertEqual(
            (event.error_code, event.category, event.correlation_id),
            (
                "STANDARD_BANK_HANDOFF_UNCERTAIN",
                "INFRASTRUCTURE",
                engine.instructions[report.payment_id].correlation_id,
            ),
        )

        def unreachable(payment):
            raise ConnectionError()

        self.adapters[self.first].availability = unreachable
        result = engine.refresh_standard_bank_availability(report.payment_id)
        self.assertEqual(
            (result.state, result.error_code),
            ("SETTLEMENT_PENDING", "STANDARD_BANK_AVAILABILITY_UNAVAILABLE"),
        )
        self.assertEqual(engine.error_router.emitted[-1].category, "INFRASTRUCTURE")

    def test_rejected_cross_route_retry_cannot_settle_on_prior_booking(self):
        engine = self.engine()
        pid = self._available(engine, self.first)
        engine.ledger.record_entry(self._ledger_entry(pid))
        retry = self.run_payment(engine, self.second, payment_id=pid)
        self.assertEqual(retry.error_code, "STANDARD_BANK_DUPLICATE_SUBMISSION")
        self.assertEqual(retry.state, "REVIEW")
        result = engine.reconcile(pid)
        self.assertFalse(result.settled)
        self.assertEqual(result.state, "REVIEW")
        self.assertEqual(len(self.adapters[self.second].sent), 0)

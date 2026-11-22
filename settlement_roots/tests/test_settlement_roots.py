"""SETTLEMENT-010 — non-production test suite for the settlement roots.

Covers every test in spec.testPlan.requiredTests:

    block_submission_when_KYC_is_incomplete
    block_submission_when_bank_account_is_unverified
    block_submission_when_bank_route_is_unverified
    block_settled_status_without_external_bank_reference
    block_reconciled_status_when_amount_does_not_match
    block_reconciled_status_when_currency_does_not_match
    block_duplicate_payment
    verify_four_eyes_approval
    verify_vault_token_resolution
    verify_eventbus_error_delivery
    verify_teams_error_delivery
    verify_dead_letter_processing
    verify_audit_record_immutability

plus a full happy-path lifecycle and the production-activation gate.
NON_PRODUCTION only — no real funds, no real bank connectivity.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from settlement_roots import (  # noqa: E402
    BankEvidence, ErrorDispatcher, PaymentInstruction, SettlementBlocked,
    SettlementRootEngine, SettlementRootRegistry, ServiceBusOutbox,
    StaticComplianceGate, StaticEvidenceAuthenticator, StaticVault,
    TeamsErrorRouter, VerificationService, load_spec)
from settlement_roots.errors import event_from  # noqa: E402
from settlement_roots.model import REQUIRED_EVIDENCE  # noqa: E402
from settlement_roots.rails import ADAPTERS  # noqa: E402
from settlement_roots.vault import resolve_token  # noqa: E402

TRUSTED_BANK = "bank-authenticated-channel"
REVIEWER_A = "reviewer.alice"
REVIEWER_B = "reviewer.bob"

ZAR_ROOT = "SETTLEMENT_ROOT_ZAR_SOUTH_AFRICA"
USD_ROOT = "SETTLEMENT_ROOT_USD_US"


# -- fakes ------------------------------------------------------------------

class FakeBusTransport:
    def __init__(self, fail_times=0):
        self.sent = []
        self.fail_times = fail_times

    def send(self, topic, message):
        if self.fail_times > 0:
            self.fail_times -= 1
            raise ConnectionError("service bus unavailable")
        self.sent.append((topic, message))
        return f"broker-{len(self.sent)}"


class FakeTeams:
    def __init__(self):
        self.messages = []

    def post(self, channel, message):
        self.messages.append((channel, dict(message)))


class FakeGateway:
    """Non-production bank gateway stub — returns a clearly-synthetic
    submission reference for testing only."""
    def __init__(self):
        self.submissions = []

    def submit(self, prepared):
        self.submissions.append(prepared)
        return {"submission_reference": f"SBX-TEST-{prepared.payment_id[:8]}",
                "accepted": True}


class InMemoryLedger:
    def __init__(self):
        self.entries = []

    def record_entry(self, entry):
        eid = entry.get("entry_id") or f"le-{len(self.entries)}"
        e = dict(entry, entry_id=eid)
        self.entries.append(e)
        return eid

    def find_entry(self, match_fields):
        for e in reversed(self.entries):
            if all(str(e.get(k)) == str(v)
                   for k, v in match_fields.items() if v not in (None, "")):
                return e
        return None


# -- fixture builders ---------------------------------------------------------

def _spec():
    return load_spec()


def _verified_zar_root(spec):
    """Build the spec registry and push the EFT route through the full
    verification workflow (all required evidence + two reviewers)."""
    registry = SettlementRootRegistry.from_spec(spec)
    root = registry.get(ZAR_ROOT)
    route = root.routes["EFT"]
    auth = StaticEvidenceAuthenticator([TRUSTED_BANK])
    vs = VerificationService(spec, authenticator=auth,
                             authorized_reviewers=[REVIEWER_A, REVIEWER_B])
    for etype in REQUIRED_EVIDENCE:
        vs.register_evidence(route, BankEvidence(
            evidence_type=etype, source=TRUSTED_BANK,
            artifact_hash=f"hash-{etype}", recorded_by="ops"))
    vs.approve_route(route, reviewer_one=REVIEWER_A, reviewer_two=REVIEWER_B)
    # Verified route attributes for the adapter
    route.attributes.update({
        "sponsoringBankId": "bank-za-01",
        "originatingBranchCode": "051001",
        "originatingAccountToken": "kv://accounts/zar-originator",
        "beneficiaryBankId": "bank-za-02",
        "beneficiaryBranchCode": "250655",
        "beneficiaryAccountToken": "kv://accounts/zar-beneficiary",
        "paymentReferenceRequired": True,
    })
    # NON_PRODUCTION enablement: simulates sandbox activation; production
    # activation remains blocked (productionActivationAuthorized=false).
    route.enabled = True
    root.enabled = True
    # verified parties
    root.originator.kyc_status = "VERIFIED"
    root.originator.account_ownership_status = "VERIFIED"
    root.originator.account_token = "kv://accounts/zar-originator"
    root.originator.legal_entity_id = "LE-ORIG-1"
    root.beneficiary.kyc_status = "VERIFIED"
    root.beneficiary.account_ownership_status = "VERIFIED"
    root.beneficiary.account_token = "kv://accounts/zar-beneficiary"
    root.beneficiary.legal_name = "Beneficiary (Test)"
    return registry, root, route


def _engine(spec=None, *, compliance=None, vault=None, gateways=None,
            transport=None, teams=None, ledger=None, registry=None):
    spec = spec or _spec()
    outbox = ServiceBusOutbox(spec, transport=transport or FakeBusTransport())
    router = TeamsErrorRouter(spec, sender=teams or FakeTeams())
    dispatcher = ErrorDispatcher(outbox, router)
    vault = vault or StaticVault({
        "kv://accounts/zar-originator": "ZA-ORIG-ACCT-001",
        "kv://accounts/zar-beneficiary": "ZA-BENE-ACCT-002",
    })
    return SettlementRootEngine(
        spec, registry or SettlementRootRegistry.from_spec(spec),
        compliance=compliance or StaticComplianceGate(),
        vault=vault,
        evidence_authenticator=StaticEvidenceAuthenticator([TRUSTED_BANK]),
        gateways=gateways or {}, dispatcher=dispatcher,
        ledger=ledger or InMemoryLedger()), outbox, router


def _instruction(payment_id="pay-001", **kw):
    base = dict(
        payment_id=payment_id, correlation_id=f"corr-{payment_id}",
        settlement_root_id=ZAR_ROOT, rail="EFT",
        originator_id="orig-1", beneficiary_id="bene-1",
        currency="ZAR", amount="1000.00", payment_purpose="Invoice 42",
        effective_date="2026-11-10", authorization_id="pending",
        compliance_case_id="CASE-1",
        originator_account_token="kv://accounts/zar-originator",
        beneficiary_account_token="kv://accounts/zar-beneficiary",
        idempotency_key=f"idem-{payment_id}",
        extra={"bank_transaction_reference": "BNK-TX-1",
               "end_to_end_id": f"e2e-{payment_id}"})
    base.update(kw)
    return PaymentInstruction(**base)


def _settled_payment(engine, registry):
    """Drive a payment to RECONCILIATION_PENDING through the evidence path."""
    ins = _instruction()
    p = engine.create_payment(ins)
    engine.authorize(ins.payment_id, maker="maker.m", checker="checker.c")
    engine.submit(ins.payment_id)
    engine.record_bank_acceptance(ins.payment_id, {
        "EXTERNAL_SUBMISSION_REFERENCE": "SBX-1",
        "BANK_ACCEPTANCE_REFERENCE": "ACC-1",
        "BANK_ACCEPTANCE_TIMESTAMP": "2026-11-10T10:00:00Z",
        "source": TRUSTED_BANK, "artifact_hash": "h1"})
    engine.record_settled(ins.payment_id, {
        "BANK_TRANSACTION_REFERENCE": "BNK-TX-1",
        "VALUE_DATE": "2026-11-10", "CURRENCY": "ZAR", "AMOUNT": "1000.00",
        "ORIGINATOR_DEBIT_CONFIRMATION": "DEB-1",
        "SETTLEMENT_CONFIRMATION": "SET-1",
        "source": TRUSTED_BANK, "artifact_hash": "h2"})
    return p


# -- the required tests ---------------------------------------------------------

class TestSettlementRoots(unittest.TestCase):

    def test_block_submission_when_KYC_is_incomplete(self):
        spec = _spec()
        registry, root, _ = _verified_zar_root(spec)
        gate = StaticComplianceGate(beneficiary_status="KYC_INCOMPLETE")
        engine, outbox, _ = _engine(spec, compliance=gate, registry=registry,
                                    gateways={"EFT": FakeGateway()})
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.create_payment(_instruction())
        self.assertEqual(ctx.exception.error_code, "KYC_INCOMPLETE")
        self.assertEqual(engine.payments["pay-001"].state, "KYC_PENDING")
        self.assertEqual(outbox.records[0].topic, "korenet-compliance-errors")

    def test_block_submission_when_bank_account_is_unverified(self):
        spec = _spec()
        registry, root, _ = _verified_zar_root(spec)
        root.beneficiary.account_ownership_status = "PENDING_VERIFICATION"
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.create_payment(_instruction())
        self.assertEqual(ctx.exception.error_code, "BENEFICIARY_ACCOUNT_UNVERIFIED")

    def test_block_submission_when_bank_route_is_unverified(self):
        # fresh spec: every route is PENDING_BANK_VERIFICATION / not enabled
        engine, outbox, _ = _engine()
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.create_payment(_instruction())
        self.assertEqual(ctx.exception.error_code, "ROUTE_NOT_VERIFIED")
        self.assertEqual(outbox.records[0].topic, "korenet-settlement-errors")

    def test_block_settled_status_without_external_bank_reference(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        ins = _instruction()
        engine.create_payment(ins)
        engine.authorize(ins.payment_id, maker="m", checker="c")
        engine.submit(ins.payment_id)
        # no evidence at all
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.record_settled(ins.payment_id, {"source": TRUSTED_BANK,
                                                 "artifact_hash": "h"})
        self.assertEqual(ctx.exception.error_code, "EVIDENCE_INCOMPLETE")
        self.assertNotEqual(engine.payments[ins.payment_id].state, "SETTLED")
        # unauthenticated source also blocks
        full = {k: "x" for k in ("BANK_TRANSACTION_REFERENCE", "VALUE_DATE",
                                 "CURRENCY", "AMOUNT",
                                 "ORIGINATOR_DEBIT_CONFIRMATION",
                                 "SETTLEMENT_CONFIRMATION")}
        full.update({"source": "korenet-dashboard", "artifact_hash": "h",
                     "CURRENCY": "ZAR", "AMOUNT": "1000.00"})
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.record_settled(ins.payment_id, full)
        self.assertEqual(ctx.exception.error_code, "UNAUTHENTICATED_EVIDENCE")

    def test_block_reconciled_status_when_amount_does_not_match(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        ledger = InMemoryLedger()
        engine, _, _ = _engine(spec, registry=registry, ledger=ledger,
                               gateways={"EFT": FakeGateway()})
        p = _settled_payment(engine, registry)
        ledger.record_entry({"payment_id": p.instruction.payment_id,
                             "external_reference": "BNK-TX-1",
                             "amount": "999.00", "currency": "ZAR"})
        ev = {k: "x" for k in ("BANK_STATEMENT_OR_AUTHENTICATED_POSTING",
                               "KORELEDGER_DEBIT",
                               "BENEFICIARY_OR_RECEIVING_BANK_CONFIRMATION",
                               "REFERENCE_MATCH", "AMOUNT_MATCH",
                               "CURRENCY_MATCH", "VALUE_DATE_MATCH",
                               "APPROVED_RECONCILIATION_RECORD")}
        ev.update({"source": TRUSTED_BANK, "artifact_hash": "h3"})
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.reconcile(p.instruction.payment_id, ev)
        self.assertEqual(ctx.exception.error_code, "RECONCILIATION_VARIANCE")
        self.assertIn("amount variance", str(ctx.exception))

    def test_block_reconciled_status_when_currency_does_not_match(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        ledger = InMemoryLedger()
        engine, _, _ = _engine(spec, registry=registry, ledger=ledger,
                               gateways={"EFT": FakeGateway()})
        p = _settled_payment(engine, registry)
        ledger.record_entry({"payment_id": p.instruction.payment_id,
                             "external_reference": "BNK-TX-1",
                             "amount": "1000.00", "currency": "USD"})
        ev = {k: "x" for k in ("BANK_STATEMENT_OR_AUTHENTICATED_POSTING",
                               "KORELEDGER_DEBIT",
                               "BENEFICIARY_OR_RECEIVING_BANK_CONFIRMATION",
                               "REFERENCE_MATCH", "AMOUNT_MATCH",
                               "CURRENCY_MATCH", "VALUE_DATE_MATCH",
                               "APPROVED_RECONCILIATION_RECORD")}
        ev.update({"source": TRUSTED_BANK, "artifact_hash": "h3"})
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.reconcile(p.instruction.payment_id, ev)
        self.assertEqual(ctx.exception.error_code, "RECONCILIATION_VARIANCE")
        self.assertIn("currency", str(ctx.exception))

    def test_block_duplicate_payment(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        engine.create_payment(_instruction("pay-dup-1"))
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.create_payment(_instruction("pay-dup-2",
                                               idempotency_key="idem-pay-dup-1"))
        self.assertEqual(ctx.exception.error_code, "DUPLICATE_PAYMENT")

    def test_verify_four_eyes_approval(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        ins = _instruction()
        engine.create_payment(ins)
        # maker == checker must fail
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.authorize(ins.payment_id, maker="same.person",
                             checker="same.person")
        self.assertEqual(ctx.exception.error_code, "FOUR_EYES_REQUIRED")
        # distinct maker/checker succeeds
        engine.authorize(ins.payment_id, maker="maker.m", checker="checker.c")
        self.assertEqual(engine.payments[ins.payment_id].state, "AUTHORIZED")

    def test_verify_vault_token_resolution(self):
        vault = StaticVault({"kv://accounts/x": "REAL-ACCT-1"})
        self.assertEqual(resolve_token(vault, "kv://accounts/x"), "REAL-ACCT-1")
        # raw account number passed where a token belongs -> hard reject
        with self.assertRaises(SettlementBlocked) as ctx:
            resolve_token(vault, "1234567890", field_name="accountToken")
        self.assertEqual(ctx.exception.error_code, "RAW_CREDENTIAL_REJECTED")
        # unknown token -> fail closed
        with self.assertRaises(SettlementBlocked) as ctx:
            resolve_token(vault, "kv://accounts/unknown")
        self.assertEqual(ctx.exception.error_code, "TOKEN_UNKNOWN")
        # no vault -> fail closed
        with self.assertRaises(SettlementBlocked):
            resolve_token(None, "kv://accounts/x")

    def test_verify_eventbus_error_delivery(self):
        transport = FakeBusTransport()
        spec = _spec()
        outbox = ServiceBusOutbox(spec, transport=transport)
        exc = SettlementBlocked("R", "SOME_ERROR", "boom",
                                category="SETTLEMENT",
                                correlation_id="c1", payment_id="p1",
                                settlement_root_id=ZAR_ROOT)
        rec = outbox.publish(event_from(exc))
        self.assertEqual(rec.status, "SENT")
        self.assertEqual(transport.sent[0][0], "korenet-settlement-errors")
        msg = transport.sent[0][1]
        for field in spec.required_event_fields:
            self.assertIn(field, msg)

    def test_verify_teams_error_delivery(self):
        teams = FakeTeams()
        spec = _spec()
        router = TeamsErrorRouter(spec, sender=teams)
        exc = SettlementBlocked("R", "SOME_ERROR", "boom",
                                category="COMPLIANCE",
                                correlation_id="c1", payment_id="p1",
                                settlement_root_id=ZAR_ROOT)
        router.route(event_from(exc))
        channel, msg = teams.messages[0]
        self.assertEqual(channel, "Compliance Errors")
        self.assertEqual(msg["correlationId"], "c1")
        self.assertEqual(msg["paymentId"], "p1")
        self.assertEqual(msg["settlementRootId"], ZAR_ROOT)
        self.assertEqual(msg["errorCode"], "SOME_ERROR")
        self.assertIn("secureCaseReference", msg)
        # prohibited data never present
        for k in msg:
            self.assertNotIn("account", k.lower())
            self.assertNotIn("secret", k.lower())

    def test_verify_dead_letter_processing(self):
        spec = _spec()
        outbox = ServiceBusOutbox(spec, transport=FakeBusTransport(fail_times=99),
                                  max_attempts=3)
        exc = SettlementBlocked("R", "ERR", "x", retryable=True)
        outbox.publish(event_from(exc))
        outbox.flush()
        outbox.flush()
        rec = outbox.records[0]
        self.assertEqual(rec.status, "DEAD_LETTER")
        self.assertEqual(len(outbox.dead_letters()), 1)

    def test_verify_audit_record_immutability(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        ins = _instruction()
        engine.create_payment(ins)
        self.assertTrue(engine.audit.verify())
        # tamper with history -> chain verification fails
        engine.audit.entries[0]["action"] = "STATE:DRAFT->SETTLED"
        self.assertFalse(engine.audit.verify())

    # -- supporting scenario coverage ----------------------------------------

    def test_happy_path_full_lifecycle_to_reconciled(self):
        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        ledger = InMemoryLedger()
        gateway = FakeGateway()
        engine, outbox, router = _engine(
            spec, registry=registry, ledger=ledger,
            gateways={"EFT": gateway})
        ins = _instruction()
        p = engine.create_payment(ins)
        engine.authorize(ins.payment_id, maker="maker.m", checker="checker.c")
        engine.submit(ins.payment_id)
        self.assertEqual(len(gateway.submissions), 1)
        engine.record_bank_acceptance(ins.payment_id, {
            "EXTERNAL_SUBMISSION_REFERENCE": "SBX-1",
            "BANK_ACCEPTANCE_REFERENCE": "ACC-1",
            "BANK_ACCEPTANCE_TIMESTAMP": "2026-11-10T10:00:00Z",
            "source": TRUSTED_BANK, "artifact_hash": "h1"})
        self.assertEqual(p.state, "PROCESSING")
        engine.record_settled(ins.payment_id, {
            "BANK_TRANSACTION_REFERENCE": "BNK-TX-1",
            "VALUE_DATE": "2026-11-10", "CURRENCY": "ZAR", "AMOUNT": "1000.00",
            "ORIGINATOR_DEBIT_CONFIRMATION": "DEB-1",
            "SETTLEMENT_CONFIRMATION": "SET-1",
            "source": TRUSTED_BANK, "artifact_hash": "h2"})
        self.assertEqual(p.state, "RECONCILIATION_PENDING")
        ledger.record_entry({"payment_id": ins.payment_id,
                             "external_reference": "BNK-TX-1",
                             "amount": "1000.00", "currency": "ZAR"})
        ev = {k: "x" for k in ("BANK_STATEMENT_OR_AUTHENTICATED_POSTING",
                               "KORELEDGER_DEBIT",
                               "BENEFICIARY_OR_RECEIVING_BANK_CONFIRMATION",
                               "REFERENCE_MATCH", "AMOUNT_MATCH",
                               "CURRENCY_MATCH", "VALUE_DATE_MATCH",
                               "APPROVED_RECONCILIATION_RECORD")}
        ev.update({"source": TRUSTED_BANK, "artifact_hash": "h3"})
        engine.reconcile(ins.payment_id, ev)
        self.assertEqual(p.state, "RECONCILED")
        self.assertTrue(engine.audit.verify())

    def test_no_manual_status_override_exists(self):
        # spec.workflow.manualStatusOverrideAllowed = false — there is no
        # public method that can force BANK_ACCEPTED/SETTLED/RECONCILED.
        engine, _, _ = _engine()
        for name in ("set_state", "force_state", "mark_settled",
                     "override_state", "set_status"):
            self.assertFalse(hasattr(engine, name), name)

    def test_production_activation_blocked(self):
        spec = _spec()
        registry, root, route = _verified_zar_root(spec)
        vs = VerificationService(
            spec, authenticator=StaticEvidenceAuthenticator([TRUSTED_BANK]),
            authorized_reviewers=[REVIEWER_A, REVIEWER_B])
        # productionActivationAuthorized is false -> always blocked
        with self.assertRaises(SettlementBlocked) as ctx:
            vs.activate_root(root)
        self.assertIn(ctx.exception.error_code,
                      ("ACTIVATION_CONDITIONS_UNMET",
                       "PRODUCTION_ACTIVATION_NOT_AUTHORIZED"))

    def test_unverified_route_evidence_rejected(self):
        spec = _spec()
        registry = SettlementRootRegistry.from_spec(spec)
        route = registry.get(ZAR_ROOT).routes["EFT"]
        vs = VerificationService(spec, authenticator=None)
        with self.assertRaises(SettlementBlocked) as ctx:
            vs.register_evidence(route, BankEvidence(
                evidence_type="BANK_LEGAL_IDENTITY", source=TRUSTED_BANK,
                artifact_hash="h", recorded_by="ops"))
        self.assertEqual(ctx.exception.error_code, "AUTHENTICATOR_MISSING")
        # dashboard-reported evidence is not authenticated
        vs = VerificationService(
            spec, authenticator=StaticEvidenceAuthenticator([]))
        with self.assertRaises(SettlementBlocked) as ctx:
            vs.register_evidence(route, BankEvidence(
                evidence_type="BANK_LEGAL_IDENTITY",
                source="KoreNet Command Center",
                artifact_hash="h", recorded_by="ops"))
        self.assertEqual(ctx.exception.error_code, "UNAUTHENTICATED_EVIDENCE")

    def test_adapter_prepare_requires_vault_and_attributes(self):
        spec = _spec()
        registry, root, route = _verified_zar_root(spec)
        ins = _instruction()
        adapter = ADAPTERS["EFT"](vault=StaticVault({
            "kv://accounts/zar-originator": "A1",
            "kv://accounts/zar-beneficiary": "A2"}))
        prepared = adapter.prepare(root, route, ins)
        self.assertEqual(prepared.rail, "EFT")
        self.assertEqual(prepared.payload["message_type"], "pain.001.001.03")
        # missing attribute -> fail closed
        route.attributes.pop("beneficiaryBranchCode")
        with self.assertRaises(SettlementBlocked):
            adapter.prepare(root, route, ins)
        route.attributes["beneficiaryBranchCode"] = "250655"
        # no gateway -> submit fails closed
        prepared = adapter.prepare(root, route, ins)
        with self.assertRaises(SettlementBlocked) as ctx:
            adapter.submit(prepared)
        self.assertEqual(ctx.exception.error_code, "BANK_GATEWAY_MISSING")

    def test_rail_change_requires_reapproval(self):
        spec = _spec()
        registry, root, route = _verified_zar_root(spec)
        # verify RTGS too, so the rail switch itself is legal
        rtgs = root.routes["RTGS"]
        auth = StaticEvidenceAuthenticator([TRUSTED_BANK])
        vs = VerificationService(spec, authenticator=auth,
                                 authorized_reviewers=[REVIEWER_A, REVIEWER_B])
        for etype in REQUIRED_EVIDENCE:
            vs.register_evidence(rtgs, BankEvidence(
                evidence_type=etype, source=TRUSTED_BANK,
                artifact_hash=f"hash-{etype}", recorded_by="ops"))
        vs.approve_route(rtgs, reviewer_one=REVIEWER_A, reviewer_two=REVIEWER_B)
        rtgs.enabled = True
        rtgs.attributes.update({
            "sendingInstitutionId": "sarb-samos", "sendingInstitutionBic": "SARBZAJJ",
            "receivingInstitutionId": "recv", "receivingInstitutionBic": "RECVZAJJ",
            "originatingAccountToken": "kv://accounts/zar-originator",
            "beneficiaryAccountToken": "kv://accounts/zar-beneficiary"})
        engine, _, _ = _engine(spec, registry=registry,
                               gateways={"EFT": FakeGateway()})
        ins = _instruction()
        engine.create_payment(ins)
        engine.authorize(ins.payment_id, maker="m", checker="c")
        # change the rail after authorization -> authorization invalidated
        ins.rail = "RTGS"
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.submit(ins.payment_id)
        self.assertEqual(ctx.exception.error_code, "AUTHORIZATION_INVALID")

    def test_bank_rejection_fails_payment(self):
        class RejectingGateway:
            def submit(self, prepared):
                return {"accepted": False, "rejection_reason": "account closed"}

        spec = _spec()
        registry, _, _ = _verified_zar_root(spec)
        engine, outbox, _ = _engine(spec, registry=registry,
                                    gateways={"EFT": RejectingGateway()})
        ins = _instruction()
        engine.create_payment(ins)
        engine.authorize(ins.payment_id, maker="m", checker="c")
        with self.assertRaises(SettlementBlocked) as ctx:
            engine.submit(ins.payment_id)
        self.assertEqual(ctx.exception.error_code, "BANK_REJECTED")
        self.assertEqual(engine.payments[ins.payment_id].state, "FAILED")
        self.assertEqual(outbox.records[-1].topic, "korenet-settlement-errors")


if __name__ == "__main__":
    unittest.main()

"""Bank-side settlement extension tests — interceptor pipeline surface.

Mirrors the Stp.Module fleet contract: presettlement posts onto the bank's
own ledger (core banking → GL → DLT failover), FINAL on external bank rails
requires bank-issued ack evidence, and Eternal Dragon Kingdom + Emperor
Satoshi orchestrate every payment.
"""

import hashlib
import hmac
import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from korenet_infrastructure.models.payment_state import PaymentState
from korenet_infrastructure.services.bank_side_settlement import (
    BANK_CREDIT,
    PRESERTTLEMENT,
    BankAckEvidence,
    BankSidePostingReceipt,
    BankSideSettlementService,
    IndeterminatePostingError,
    PresettlementError,
    SettlementInstruction,
    _map_ack,
    sign_lick_payload,
)
from korenet_infrastructure.services.interceptor import KorePaymentInterceptor
from korenet_infrastructure.banking_rails.base import (
    PaymentResponse,
    PaymentStatus,
)


def _ins(**over) -> SettlementInstruction:
    base = dict(
        payment_id="KID-TXN-TEST",
        uetr="e2e9f4c1-0000-4000-8000-abcdef123456",
        amount=1000.00,
        currency="ZAR",
        beneficiary_account="1234567890",
        beneficiary_name="Test Beneficiary",
        correlation_id="corr-1",
        idempotency_key="idem-1",
        routing={"beneficiaryId": "Ben-1", "creditorAgentBic": "SBZAZAJJ"},
    )
    base.update(over)
    return SettlementInstruction(**base)


# ─── LICK signing ────────────────────────────────────────────────────────────


class TestLickSigning:
    def test_sign_matches_hmac_contract(self):
        key = b"unit-test-key-32bytes-padding!!"
        payload = "acct|100.0|ZAR|DEBIT"
        ts = 1700000000
        expected = hmac.new(
            key, f"{payload}\n{ts}".encode(), hashlib.sha256
        ).hexdigest()
        assert sign_lick_payload(payload, ts, key) == expected

    def test_non_json_payload_not_reserialized(self):
        key = b"k" * 32
        payload = "  a|b|c  "
        ts = 1
        # non-JSON → trimmed payload is the canonical form
        expected = hmac.new(
            key, f"a|b|c\n{ts}".encode(), hashlib.sha256
        ).hexdigest()
        assert sign_lick_payload(payload, ts, key) == expected

    def test_json_payload_canonicalized(self):
        key = b"k" * 32
        sig = sign_lick_payload('{"b":1,"a":2}', 5, key)
        # JsonDocument round-trip preserves document order, compacts only
        expected = hmac.new(
            key, '{"b":1,"a":2}\n5'.encode(), hashlib.sha256
        ).hexdigest()
        assert sig == expected


# ─── Ack evidence mapping + matching ─────────────────────────────────────────


class TestBankAckEvidence:
    def test_ingestor_shape_maps_bank_issued(self):
        doc = {
            "uetr": "e2e9f4c1-0000-4000-8000-abcdef123456",
            "source": "camt.054",
            "evidenceClass": "beneficiary_credit",
            "amount": "1000.00",
            "currency": "ZAR",
            "bankReference": "BANK-REF-1",
            "rawPayloadSha256": "ab" * 32,
            "capturedAt": "2026-12-19T10:00:00Z",
        }
        ack = _map_ack(doc)
        assert ack is not None
        assert ack.bank_issued is True
        assert ack.evidence_hash == "ab" * 32
        assert ack.channel == "camt.054"
        assert ack.amount == Decimal("1000.00")

    def test_transport_ack_not_bank_issued(self):
        doc = {
            "messageType": "MT012",
            "bankReference": "X",
            "evidenceClass": "transport_ack",
            "rawPayloadSha256": "cd" * 32,
        }
        ack = _map_ack(doc)
        assert ack is not None
        assert ack.bank_issued is False

    def test_uetr_bound_ack_matches_without_restated_fields(self):
        ins = _ins()
        ack = BankAckEvidence(
            payment_id=ins.payment_id,
            bank_reference="BANK-REF-9",
            channel="camt.054",
            amount=Decimal("1000.00"),
            currency="ZAR",
            uetr=ins.uetr,
            bank_issued=True,
            verified=True,
        )
        assert ack.matches(ins)

    def test_uetr_mismatch_never_matches(self):
        ins = _ins()
        ack = BankAckEvidence(
            payment_id=ins.payment_id,
            bank_reference="BANK-REF-9",
            channel="camt.054",
            amount=Decimal("1000.00"),
            currency="ZAR",
            uetr="different-uetr",
            bank_issued=True,
            verified=True,
        )
        assert not ack.matches(ins)

    def test_amount_mismatch_never_matches(self):
        ins = _ins()
        ack = BankAckEvidence(
            payment_id=ins.payment_id,
            bank_reference="BANK-REF-9",
            channel="camt.054",
            amount=Decimal("999.99"),
            currency="ZAR",
            uetr=ins.uetr,
            bank_issued=True,
            verified=True,
        )
        assert not ack.matches(ins)

    def test_beneficiary_destination_path_matches(self):
        ins = _ins()
        ack = BankAckEvidence(
            payment_id=ins.payment_id,
            bank_reference="BANK-REF-10",
            channel="pain.002",
            amount=Decimal("1000.00"),
            currency="ZAR",
            beneficiary_id="Ben-1",
            destination_address="1234567890",
            bank_issued=True,
            verified=True,
        )
        assert ack.matches(ins)


# ─── Service-level posting channels ──────────────────────────────────────────


class _ScriptedService(BankSideSettlementService):
    """Service with scripted HTTP responses — no real network."""

    def __init__(self, responses):
        # korechain url set → enabled; urls never actually called because
        # _post_json_status is overridden.
        super().__init__(
            core_banking_connectors_url="http://connectors.test",
            bank_side_connector_id="FINACLE",
            korechain_settlement_url="http://korechain.test",
        )
        self._responses = list(responses)
        self.calls = []

    def _post_json_status(self, url, payload, ins):
        self.calls.append((url, payload))
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class TestPresettlementChannels:
    def test_core_posted_returns_receipt(self):
        svc = _ScriptedService(
            [({"success": True, "postingState": "POSTED", "transactionId": "TX-1"}, 200)]
        )
        receipt = svc.presettle(_ins())
        assert receipt.channel == "CORE_BANKING:FINACLE"
        assert receipt.posting_id == "TX-1"
        assert receipt.kind == PRESERTTLEMENT
        # first URL tried is the connector registry path
        assert "/api/v1/connectors/FINACLE/posting/execute" in svc.calls[0][0]
        # payload carries the posting contract + LICK signature fields
        payload = svc.calls[0][1]
        assert payload["postingType"] == "DEBIT"
        assert payload["paymentId"].endswith(":preserttlement")
        assert payload["lickSignature"]
        assert payload["lickTimestamp"]

    def test_core_404_falls_to_gateway_path(self):
        svc = _ScriptedService(
            [
                ({"error": "not found"}, 404),
                ({"success": True, "postingState": "POSTED", "transactionId": "TX-2"}, 200),
            ]
        )
        receipt = svc.presettle(_ins())
        assert receipt.posting_id == "TX-2"
        assert "/api/v1/gateway/core-banking/FINACLE/" in svc.calls[1][0]

    def test_core_refused_falls_through_to_dlt(self):
        svc = _ScriptedService(
            [
                ({"success": False, "postingState": "REJECTED", "rejectReason": "closed"}, 401),
                ({"transactionHash": "0xabc"}, 200),
            ]
        )
        receipt = svc.presettle(_ins())
        assert receipt.channel == "KORECHAIN_DLT"
        assert receipt.reference == "0xabc"

    def test_indeterminate_never_fails_over(self):
        svc = _ScriptedService(
            [({"success": False, "postingState": "PENDING"}, 200)]
        )
        with pytest.raises(IndeterminatePostingError):
            svc.presettle(_ins())
        # no failover call was made
        assert len(svc.calls) == 1

    def test_transport_error_is_indeterminate(self):
        svc = _ScriptedService([TimeoutError("boom")])
        with pytest.raises(IndeterminatePostingError):
            svc.presettle(_ins())

    def test_no_channels_fails_closed(self):
        svc = BankSideSettlementService()
        assert not svc.enabled
        with pytest.raises(PresettlementError):
            svc.presettle(_ins())


class TestBankCredit:
    def test_core_credit_posted(self):
        svc = _ScriptedService(
            [({"success": True, "postingState": "POSTED", "transactionId": "CR-1"}, 200)]
        )
        ack = BankAckEvidence(
            payment_id="KID-TXN-TEST",
            bank_reference="BANK-REF-1",
            channel="camt.054",
            bank_issued=True,
        )
        receipt = svc.post_bank_credit(_ins(), ack)
        assert receipt.channel == "CORE_BANKING:FINACLE"
        assert receipt.kind == BANK_CREDIT
        payload = svc.calls[0][1]
        assert "bankRef BANK-REF-1" in payload["remittanceInfo"]

    def test_ack_evidence_channel_when_no_gl(self):
        svc = BankSideSettlementService(core_banking_connectors_url="")
        # enabled via korechain only — but core unconfigured → falls to
        # ack-evidence channel since no GL endpoint
        svc.korechain_url = "http://korechain.test"
        ack = BankAckEvidence(
            payment_id="KID-TXN-TEST",
            bank_reference="BANK-REF-2",
            channel="MT910",
            bank_issued=True,
        )
        receipt = svc.post_bank_credit(_ins(), ack)
        assert receipt.channel == "BANK_ACK_EVIDENCE"
        assert receipt.reference == "BANK-REF-2"


class TestAckIngest:
    def test_self_asserted_ack_refused(self):
        svc = BankSideSettlementService(korechain_settlement_url="http://x")
        with pytest.raises(ValueError):
            svc.ingest_ack(
                {
                    "paymentId": "KID-TXN-TEST",
                    "bankReference": "X",
                    "channel": "MANUAL",
                    "amount": "1000.00",
                    "currency": "ZAR",
                    "uetr": "e2e9f4c1-0000-4000-8000-abcdef123456",
                    # no bankIssued flag, no evidenceClass, no evidence hash
                }
            )

    def test_bank_issued_ack_recorded_and_matched(self):
        svc = BankSideSettlementService(korechain_settlement_url="http://x")
        ins = _ins()
        ack = svc.ingest_ack(
            {
                "paymentId": ins.payment_id,
                "bankReference": "BANK-REF-7",
                "channel": "camt.054",
                "amount": "1000.00",
                "currency": "ZAR",
                "uetr": ins.uetr,
                "evidenceClass": "beneficiary_credit",
                "rawPayloadSha256": "ef" * 32,
            }
        )
        assert ack.bank_issued and ack.verified
        assert svc.fetch_ack(ins) is not None


# ─── Interceptor integration ─────────────────────────────────────────────────


class _FakeRailDispatcher:
    is_initialized = True

    def __init__(self):
        self.requests = []

    def dispatch_payment(self, req, rail_override=None):
        self.requests.append(req)
        return PaymentResponse(
            kore_id=req.kore_id,
            uetr=req.uetr,
            rail_payment_id="RAIL-PAY-1",
            status=PaymentStatus.ACKNOWLEDGED,
            rail_status="ACCP",
            settlement_reference="SETTLE-REF-1",
        )


class _FakeBankSide(BankSideSettlementService):
    def __init__(self, ack=None):
        super().__init__(korechain_settlement_url="http://fake-dlt")
        self.ack = ack
        self.presettled = []
        self.credits = []
        self.released = []
        self.orchestrated = []

    def assign_orchestrators(self, ins):
        self.orchestrated.append(ins.payment_id)
        return {
            "payment_id": ins.payment_id,
            "correlation_id": ins.correlation_id,
            "orchestrators": ["eternal-dragon-kingdom", "emperor-satoshi"],
            "delivery_mode": "EVENT_BUS",
        }

    def presettle(self, ins):
        self.presettled.append(ins.payment_id)
        return BankSidePostingReceipt(
            posting_id="PRE-1",
            kind=PRESERTTLEMENT,
            channel="CORE_BANKING:FINACLE",
            reference="PRE-REF-1",
        )

    def fetch_ack(self, ins):
        return self.ack

    def post_bank_credit(self, ins, ack):
        self.credits.append((ins.payment_id, ack.bank_reference))
        return BankSidePostingReceipt(
            posting_id="CR-1",
            kind=BANK_CREDIT,
            channel="CORE_BANKING:FINACLE",
            reference="CR-REF-1",
        )

    def release_presettlement(self, ins):
        self.released.append(ins.payment_id)


class TestInterceptorBankSide:
    def _pay(self, interceptor, tmp_path):
        return interceptor.process_payment(
            amount=1000.00,
            currency="ZAR",
            sender_name="Kore Collective",
            sender_bic="FIRNZAJJ",
            sender_account="62792281311",
            beneficiary_name="Test Beneficiary",
            beneficiary_account="1234567890",
            beneficiary_country="ZA",
            receiver_bic="SBZAZAJJ",
            payment_type="EFT",
            bank_slip_data={"type": "EFT", "reference": "TEST-BS"},
        )

    def test_external_rail_waits_for_bank_ack(self, tmp_path):
        bank_side = _FakeBankSide(ack=None)
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=str(tmp_path),
            rail_dispatcher=_FakeRailDispatcher(),
            bank_side_settlement=bank_side,
        )
        txn = self._pay(interceptor, tmp_path)

        assert txn.state == PaymentState.POST_SETTLEMENT_MONITORING
        assert txn.metadata.get("awaiting_bank_ack") is True
        assert txn.metadata["bank_side"]["presettlement"]["channel"] == (
            "CORE_BANKING:FINACLE"
        )
        assert txn.metadata["bank_side"]["orchestration"]["orchestrators"] == [
            "eternal-dragon-kingdom",
            "emperor-satoshi",
        ]
        states = [h.to_state for h in txn.state_machine.history]
        assert PaymentState.PRESERTTLED in states
        assert PaymentState.FINAL_SETTLED not in states
        assert bank_side.presettled == [txn.kore_id]

    def test_bank_ack_promotes_to_final(self, tmp_path):
        ins_holder = {}

        class AckBankSide(_FakeBankSide):
            def fetch_ack(self, ins):
                ins_holder["ins"] = ins
                return BankAckEvidence(
                    payment_id=ins.payment_id,
                    bank_reference="BANK-REF-ACK",
                    channel="camt.054",
                    amount=Decimal("1000.00"),
                    currency="ZAR",
                    uetr=ins.uetr,
                    bank_issued=True,
                    verified=True,
                )

        bank_side = AckBankSide()
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=str(tmp_path),
            rail_dispatcher=_FakeRailDispatcher(),
            bank_side_settlement=bank_side,
        )
        txn = self._pay(interceptor, tmp_path)

        assert txn.state == PaymentState.FINAL_SETTLED
        assert txn.metadata["bank_ack"]["bank_reference"] == "BANK-REF-ACK"
        assert txn.metadata["bank_side"]["bank_credit"]["channel"] == (
            "CORE_BANKING:FINACLE"
        )
        assert bank_side.credits == [(txn.kore_id, "BANK-REF-ACK")]

    def test_ingested_ack_promotes_via_poll(self, tmp_path):
        bank_side = _FakeBankSide(ack=None)
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=str(tmp_path),
            rail_dispatcher=_FakeRailDispatcher(),
            bank_side_settlement=bank_side,
        )
        txn = self._pay(interceptor, tmp_path)
        assert txn.state == PaymentState.POST_SETTLEMENT_MONITORING

        ins = SettlementInstruction(**txn.metadata["bank_side_instruction"])
        promoted = interceptor.ingest_bank_ack(
            txn.kore_id,
            {
                "paymentId": txn.kore_id,
                "bankReference": "BANK-REF-LATE",
                "channel": "pain.002",
                "amount": "1000.00",
                "currency": "ZAR",
                "uetr": ins.uetr,
                "evidenceClass": "end_to_end",
                "rawPayloadSha256": "aa" * 32,
            },
        )
        assert promoted is True
        assert txn.state == PaymentState.FINAL_SETTLED
        assert bank_side.credits == [(txn.kore_id, "BANK-REF-LATE")]

    def test_internal_settlement_still_final(self, tmp_path):
        """No external rail → KoreNet domestic settlement authority; the
        internal path still reaches FINAL_SETTLED (presettlement recorded)."""
        bank_side = _FakeBankSide(ack=None)
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=str(tmp_path),
            bank_side_settlement=bank_side,
        )
        txn = self._pay(interceptor, tmp_path)
        assert txn.state == PaymentState.FINAL_SETTLED
        assert bank_side.presettled == [txn.kore_id]

    def test_presettlement_failure_fails_closed(self, tmp_path):
        class FailingBankSide(_FakeBankSide):
            def presettle(self, ins):
                raise PresettlementError("no channel operable")

        bank_side = FailingBankSide()
        interceptor = KorePaymentInterceptor(
            paypack_output_dir=str(tmp_path),
            rail_dispatcher=_FakeRailDispatcher(),
            bank_side_settlement=bank_side,
        )
        txn = self._pay(interceptor, tmp_path)
        assert txn.state == PaymentState.FAILED
        assert txn.metadata.get("bank_side_error")

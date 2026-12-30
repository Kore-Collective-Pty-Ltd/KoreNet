"""Behavioral tests for the USETTL universal-settlement rail adapters.

Real execution against the durable settlement engine in a temp data dir —
no mocks of the thing under test. Verifies per owner instruction 2026-12-25:
  - all four tiers execute REAL settlement (no shadow mode exists)
  - honest truth classification (POSTED_INTERNAL, never fabricated SETTLED)
  - tier differentiation is functional: LICK posture, evidence bundles,
    omega111 verification lanes
  - fail-closed refusals are terminal — never cascade-evaded
"""

import os
import sys
import uuid
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

os.environ.setdefault("LICK_HMAC_KEY", "test-lick-key-not-production")

from banking.failover import FailoverOrchestrator
from banking.usettl import build_usettl_adapters
from banking.usettl.base import TerminalRailError
from core.eventbus.bus import EventBus
from core.ledger.engine import LedgerEngine
from core.settlement.engine import SettlementEngine


def _stack(tmp_path):
    os.environ["KORENET_SETTLEMENT_DATA_DIR"] = str(tmp_path)
    bus = EventBus()
    ledger = LedgerEngine()
    engine = SettlementEngine(bus, ledger, data_dir=str(tmp_path))
    return bus, ledger, engine


def _payment(**over):
    p = {
        "reference": f"USETTL-{uuid.uuid4().hex[:12].upper()}",
        "currency": "ZAR",
        "amount": "45000000.00",
        "debtorAccount": "STANDARDBANK-SETTLEMENT",
        "creditorAccount": "BENEFICIARY-ZAR-001",
        "debtorName": "Standard Bank Settlement Pool",
        "creditorName": "Beneficiary",
        "remittanceInfo": "crossing settlement",
    }
    p.update(over)
    return p


def _fund(ledger, payment):
    d = ledger.create_account(payment["debtorAccount"], payment["currency"])
    ledger.create_account(payment["creditorAccount"], payment["currency"])
    if d.balance < Decimal(str(payment["amount"])):
        d.balance = Decimal(str(payment["amount"]))


@pytest.mark.parametrize("tier", ["SOVEREIGN", "MASTERQUANTUM", "OMEGASUPREME", "OMEGA111"])
def test_every_tier_executes_real_settlement(tmp_path, tier):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment()
    _fund(ledger, payment)

    instruction = adapters[tier].build_instruction(payment)
    corr = f"corr-{uuid.uuid4().hex}"
    result = adapters[tier].send(instruction, correlation_id=corr, shadow_mode=False)

    assert result["accepted"] is True
    assert result["status"] == "POSTED_INTERNAL"  # honest — never fabricated SETTLED
    assert result["truthClass"] != "SETTLED"
    creditor = ledger.create_account(payment["creditorAccount"], payment["currency"])
    assert creditor.balance == Decimal(payment["amount"])  # real value moved


def test_shadow_mode_refused_fail_closed(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment()
    _fund(ledger, payment)
    instruction = adapters["SOVEREIGN"].build_instruction(payment)

    with pytest.raises(TerminalRailError, match="no shadow mode"):
        adapters["SOVEREIGN"].send(instruction, correlation_id=f"corr-{uuid.uuid4().hex}", shadow_mode=True)


def test_masterquantum_requires_lick_key(tmp_path, monkeypatch):
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK__HmacKey", raising=False)
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)

    with pytest.raises(TerminalRailError, match="LICK_HMAC_KEY"):
        adapters["MASTERQUANTUM"].build_instruction(_payment())
    # sovereign tier needs no key — availability cascade is legitimate
    assert adapters["SOVEREIGN"].build_instruction(_payment())["rail"] == "SOVEREIGN"


def test_masterquantum_tampered_signature_refused(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment()
    _fund(ledger, payment)
    instruction = adapters["MASTERQUANTUM"].build_instruction(payment)
    instruction["amount"] = "999999999.00"  # tamper after signing

    with pytest.raises(TerminalRailError, match="signature verification failed"):
        adapters["MASTERQUANTUM"].send(instruction, correlation_id=f"corr-{uuid.uuid4().hex}", shadow_mode=False)
    creditor = ledger.create_account(payment["creditorAccount"], payment["currency"])
    assert creditor.balance == 0  # nothing moved


def test_omega111_unadmitted_currency_terminal_no_cascade(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    failover = FailoverOrchestrator(bus, adapters)
    payment = _payment(currency="XXX")  # not in the admission set
    _fund(ledger, payment)

    payloads = {}
    for tier in ("OMEGA111", "SOVEREIGN"):
        try:
            payloads[tier] = adapters[tier].build_instruction(payment)
        except ValueError:
            pass

    result = failover.execute(
        rails_in_order=["OMEGA111", "SOVEREIGN"],
        rail_payloads=payloads,
        correlation_id=f"corr-{uuid.uuid4().hex}",
        shadow_mode=False,
    )
    assert result["accepted"] is False
    assert result.get("terminal") is True  # no cascade to lenient SOVEREIGN
    creditor = ledger.create_account(payment["creditorAccount"], payment["currency"])
    assert creditor.balance == 0


def test_omega111_verification_lanes_attest_evidence(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment()
    _fund(ledger, payment)
    instruction = adapters["OMEGA111"].build_instruction(payment)
    adapters["OMEGA111"].send(instruction, correlation_id=f"corr-{uuid.uuid4().hex}", shadow_mode=False)
    lanes = instruction["evidence"]["omega111VerificationLanes"]
    for lane in ("lane:amount", "lane:accounts", "lane:currency", "lane:correlation", "lane:reference"):
        assert lane in lanes


def test_omegasupreme_evidence_bundle_chains_instruction(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    instruction = adapters["OMEGASUPREME"].build_instruction(_payment(correlationId="corr-x"))
    ev = instruction["evidence"]
    assert ev["chainHash"] and len(ev["chainHash"]) == 64
    assert ev["instructionHash"] and ev["bundleClass"] == "omegasupreme-instruction-evidence"


def test_duplicate_instruction_never_reexecutes(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment()
    _fund(ledger, payment)
    instruction = adapters["SOVEREIGN"].build_instruction(payment)
    corr = f"corr-{uuid.uuid4().hex}"

    first = adapters["SOVEREIGN"].send(instruction, correlation_id=corr, shadow_mode=False)
    second = adapters["SOVEREIGN"].send(instruction, correlation_id=corr, shadow_mode=False)

    assert first["accepted"] is True
    assert second["duplicate"] is True or second["status"] == first["status"]
    creditor = ledger.create_account(payment["creditorAccount"], payment["currency"])
    assert creditor.balance == Decimal(payment["amount"])  # exactly once


def test_debtor_equals_creditor_refused(tmp_path):
    bus, ledger, engine = _stack(tmp_path)
    adapters = build_usettl_adapters(bus, engine)
    payment = _payment(creditorAccount="STANDARDBANK-SETTLEMENT")
    _fund(ledger, payment)
    instruction = adapters["OMEGA111"].build_instruction(payment)
    with pytest.raises(TerminalRailError):
        adapters["OMEGA111"].send(instruction, correlation_id=f"corr-{uuid.uuid4().hex}", shadow_mode=False)


def test_orchestrator_end_to_end_usettl(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_SETTLEMENT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LICK_HMAC_KEY", "test-lick-key-not-production")
    from agents.orchestrator import SovereignOrchestrator

    orch = SovereignOrchestrator()
    result = orch.process_payment(
        {
            **_payment(),
            "correlationId": f"corr-{uuid.uuid4().hex}",
            "corridor": "ZAR-ZAR",
        },
        shadow_mode=False,
    )
    assert result["accepted"] is True, result
    assert result["rail"] == "OMEGA111"  # apex tier preferred
    assert result["settlementStatus"] == "POSTED_INTERNAL"
    assert result["entryId"]

"""Truth/durability/dedupe tests for core.settlement (BYPASS-AUDIT H3/L2).

Covers:
  * restart durability — balances, entries and idempotency survive a fresh
    LedgerEngine + SettlementEngine over the same data dir;
  * duplicate-instruction dedupe — a repeat delivery returns the ORIGINAL
    outcome and never double-posts; a mutated instruction fails closed;
  * internal-credit truth — an internal ledger posting is reported as
    DESTINATION_POSTING / internal milestone, NEVER as beneficiary credit or
    SETTLED.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from core.eventbus.bus import EventBus
from core.ledger.engine import LedgerEngine
from core.settlement.engine import (
    STATUS_INDETERMINATE,
    STATUS_POSTED_INTERNAL,
    STATUS_REJECTED,
    SettlementEngine,
    SettlementRequest,
)


def _funded_engine(data_dir, bus=None):
    bus = bus or EventBus()
    ledger = LedgerEngine()
    src = ledger.create_account("SRC", "ZAR")
    src.balance = Decimal("1000.00")
    ledger.create_account("DST", "ZAR")
    engine = SettlementEngine(bus, ledger, data_dir=str(data_dir))
    return engine, ledger, bus


def _request(**over):
    kw = dict(
        correlation_id="corr-1",
        runbook_id="RB-MASTER-SOVEREIGN-FULL-STACK-V1",
        source_account="SRC",
        destination_account="DST",
        amount=Decimal("100.00"),
        reference="ref-1",
        shadow_mode=False,
    )
    kw.update(over)
    return SettlementRequest(**kw)


class TestRestartDurability:
    def test_balances_and_entries_survive_restart(self, tmp_path):
        engine, ledger, _ = _funded_engine(tmp_path)
        result = engine.process(_request())
        assert result.accepted and result.status == STATUS_POSTED_INTERNAL
        assert ledger.get_account("SRC").balance == Decimal("900.00")
        assert ledger.get_account("DST").balance == Decimal("100.00")

        # "Restart": brand-new ledger + engine over the same data dir.
        ledger2 = LedgerEngine()
        engine2 = SettlementEngine(EventBus(), ledger2, data_dir=str(tmp_path))

        assert ledger2.get_account("SRC").balance == Decimal("900.00")
        assert ledger2.get_account("DST").balance == Decimal("100.00")
        assert len(ledger2.list_entries()) == 1
        assert (
            ledger2.list_entries()[0].entry_id == result.ledger_entry_id
        )

    def test_new_payment_after_restart_posts_against_durable_balances(
        self, tmp_path
    ):
        engine, ledger, _ = _funded_engine(tmp_path)
        engine.process(_request())

        ledger2 = LedgerEngine()
        engine2 = SettlementEngine(EventBus(), ledger2, data_dir=str(tmp_path))
        ledger2.get_account("SRC").balance += Decimal("500.00")

        result = engine2.process(
            _request(correlation_id="corr-2", reference="ref-2",
                     amount=Decimal("50.00"))
        )
        assert result.accepted
        assert ledger2.get_account("SRC").balance == Decimal("1350.00")
        assert ledger2.get_account("DST").balance == Decimal("150.00")
        assert len(ledger2.list_entries()) == 2


class TestDuplicateInstructionDedupe:
    def test_repeat_delivery_returns_original_outcome_no_double_post(
        self, tmp_path
    ):
        engine, ledger, bus = _funded_engine(tmp_path)
        first = engine.process(_request())
        second = engine.process(_request())

        assert second.accepted
        assert second.duplicate is True
        assert second.ledger_entry_id == first.ledger_entry_id
        assert second.status == first.status
        # Balance moved exactly once.
        assert ledger.get_account("SRC").balance == Decimal("900.00")
        assert ledger.get_account("DST").balance == Decimal("100.00")
        assert len(ledger.list_entries()) == 1

        dedupe_events = [
            e for e in bus.get_events("korenet-ops-events")
            if e.get("stage") == "settlement.dedupe"
        ]
        assert dedupe_events and dedupe_events[0]["status"] == "DUPLICATE_SUPPRESSED"

    def test_dedupe_survives_restart(self, tmp_path):
        engine, ledger, _ = _funded_engine(tmp_path)
        first = engine.process(_request())

        ledger2 = LedgerEngine()
        engine2 = SettlementEngine(EventBus(), ledger2, data_dir=str(tmp_path))
        again = engine2.process(_request())

        assert again.duplicate is True
        assert again.ledger_entry_id == first.ledger_entry_id
        assert len(ledger2.list_entries()) == 1
        assert ledger2.get_account("DST").balance == Decimal("100.00")

    def test_mutated_instruction_same_payment_id_fails_closed(self, tmp_path):
        engine, ledger, _ = _funded_engine(tmp_path)
        engine.process(_request())

        mutated = engine.process(_request(amount=Decimal("250.00")))
        assert mutated.accepted is False
        assert mutated.status == STATUS_REJECTED
        # No second posting, no balance change.
        assert len(ledger.list_entries()) == 1
        assert ledger.get_account("DST").balance == Decimal("100.00")

    def test_rejected_instruction_retry_returns_recorded_rejection(
        self, tmp_path
    ):
        engine, ledger, _ = _funded_engine(tmp_path)
        # Insufficient funds: SRC only has 1000 but we ask for 5000 after
        # a first successful drain? Simpler: debit account with no funds.
        ledger.create_account("POOR", "ZAR")  # balance 0
        bad = _request(
            correlation_id="corr-poor",
            source_account="POOR",
            reference="ref-poor",
            amount=Decimal("10.00"),
        )
        r1 = engine.process(bad)
        assert r1.accepted is False and r1.status == STATUS_REJECTED

        r2 = engine.process(bad)
        assert r2.accepted is False
        assert r2.duplicate is True
        assert r2.status == STATUS_REJECTED  # original outcome, not re-executed


class TestInternalCreditTruth:
    def test_internal_posting_is_never_reported_as_settled_or_credit(
        self, tmp_path
    ):
        engine, ledger, bus = _funded_engine(tmp_path)
        result = engine.process(_request())

        assert result.status == STATUS_POSTED_INTERNAL
        assert result.status != "SETTLED"
        assert result.evidence_class == "destination_posting"
        assert result.truth_class == "internal_ledger_posting"

        events = bus.get_events("korenet-settlement-events")
        assert len(events) == 1
        ev = events[0]
        assert ev["status"] == STATUS_POSTED_INTERNAL
        assert ev["status"] != "SETTLED"
        payload = ev["payload"]
        assert payload["evidenceClass"] == "destination_posting"
        assert payload["truthClass"] == "internal_ledger_posting"
        assert payload["beneficiaryCredit"] is False
        assert payload["endToEnd"] is False
        assert payload["fencingEpoch"] >= 1

        # The truth model itself confirms: only a DESTINATION_POSTING fact
        # exists — no beneficiary_credit, no end_to_end.
        facts = engine._facts.facts("corr-1")
        classes = {f.evidence_class.value for f in facts}
        assert classes == {"destination_posting"}
        assert engine._facts.beneficiary_credited("corr-1") is False

    def test_shadow_mode_is_labelled_shadow_internal(self, tmp_path):
        engine, ledger, bus = _funded_engine(tmp_path)
        result = engine.process(_request(shadow_mode=True))
        assert result.status == "SHADOW_POSTED_INTERNAL"
        ev = bus.get_events("korenet-settlement-events")[0]
        assert ev["status"] == "SHADOW_POSTED_INTERNAL"
        assert ev["payload"]["beneficiaryCredit"] is False

    def test_indeterminate_when_dedupe_without_outcome(self, tmp_path, monkeypatch):
        """Crash between dedupe intent and outcome commit => INDETERMINATE,
        never a silent resubmit."""
        engine, ledger, _ = _funded_engine(tmp_path)

        # Simulate a crash: record the dedupe intent directly, no outcome.
        ihash = SettlementEngine._instruction_hash(_request())
        engine._dedupe.check("corr-1", ihash, channel="settlement.submit")

        result = engine.process(_request())
        assert result.accepted is False
        assert result.status == STATUS_INDETERMINATE
        assert result.duplicate is True
        # Nothing was posted.
        assert len(ledger.list_entries()) == 0

"""Tests for the Kore Financial Pipeline Reporting stage (end-to-end trace).

Covers the canonical-stage trace, overall verdict derivation, KoreID anchoring,
and tamper-evident verification. Fail-closed, deterministic.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
from kore_pipeline_integration import (  # noqa: E402
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from kore_pipeline_reporting import (  # noqa: E402
    PipelineReporter,
    PipelineTraceRecord,
    StageRecord,
    StageStatus,
)


def _obj(**over):
    base = {
        "koreId": koreid.mint("ENT", "PIPE", {"n": 1}),
        "entityType": "org",
        "legalName": "Acme Trading Ltd",
        "jurisdiction": "ZA",
        "account": {
            "bankKoreId": koreid.mint("BANK", "PIPE", {"n": 2}),
            "vaultType": "nostro",
        },
        "transaction": {
            "transactionId": "TX-1",
            "amount": "1000.00",
            "currency": "USD",
            "timestamp": "2026-07-10T10:30:00Z",
            "sourceKoreId": koreid.mint("SRC", "PIPE", {"n": 3}),
            "destinationKoreId": koreid.mint("DST", "PIPE", {"n": 4}),
        },
        "routing": {
            "koreRouteId": koreid.mint("ROUTE", "PIPE", {"n": 5}),
            "path": ["kore", "vault", "settlement"],
        },
        "risk": {"riskScore": "low", "expectedBehavior": "trade-settlement"},
        "compliance": {
            "sanctionsStatus": "clear",
            "pepStatus": False,
            "countryRisk": "low",
        },
    }
    base.update(over)
    return base


CANONICAL = ("kore", "vault", "execution", "settlement", "treasury", "reporting")


def test_trace_has_all_canonical_stages_in_order():
    rec = PipelineReporter().build_trace(_obj())
    assert isinstance(rec, PipelineTraceRecord)
    assert tuple(s.stage for s in rec.stages) == CANONICAL


def test_clean_object_overall_pass():
    rec = PipelineReporter().build_trace(_obj())
    assert rec.overall is StageStatus.PASS
    assert rec.stages[0].status is StageStatus.PASS  # kore
    assert rec.anchor.startswith("KID-PIPEREP-PIPE-")


def test_sanctioned_object_overall_block():
    prov = StaticScreeningProvider(sanctioned_names=["Acme Trading Ltd"])
    rec = PipelineReporter(screening_provider=prov).build_trace(_obj())
    assert rec.overall is StageStatus.BLOCK
    settlement = next(s for s in rec.stages if s.stage == "settlement")
    assert settlement.status is StageStatus.BLOCK


def test_pep_object_overall_hold():
    rec = PipelineReporter().build_trace(
        _obj(
            compliance={
                "sanctionsStatus": "clear",
                "pepStatus": True,
                "countryRisk": "low",
            }
        )
    )
    assert rec.overall is StageStatus.HOLD
    execution = next(s for s in rec.stages if s.stage == "execution")
    assert execution.status is StageStatus.HOLD


def test_settlement_stage_records_instruction_id():
    settlement = type("S", (), {"id": "KID-SETL-X"})()
    rec = PipelineReporter().build_trace(_obj(), settlement=settlement)
    st = next(s for s in rec.stages if s.stage == "settlement")
    assert "KID-SETL-X" in st.refs
    assert st.status is StageStatus.PASS


def test_treasury_pending_when_cleared():
    rec = PipelineReporter().build_trace(_obj())
    treasury = next(s for s in rec.stages if s.stage == "treasury")
    assert treasury.status is StageStatus.PENDING


def test_trace_chain_matches_stage_anchors():
    rec = PipelineReporter().build_trace(_obj())
    assert rec.trace_chain == tuple(s.anchor for s in rec.stages)
    # reporting stage anchor is the record anchor
    assert rec.stages[-1].anchor == rec.anchor


def test_verify_true_for_untampered_record():
    reporter = PipelineReporter()
    rec = reporter.build_trace(_obj())
    assert reporter.verify(rec) is True


def test_verify_false_when_chain_tampered():
    reporter = PipelineReporter()
    rec = reporter.build_trace(_obj())
    # tamper: swap the execution-stage anchor
    tampered_stages = tuple(
        (
            StageRecord(
                s.stage,
                s.status,
                "KID-FAKE-PIPE-20260101-deadbeefdeadbeef",
                s.detail,
                s.refs,
            )
            if s.stage == "execution"
            else s
        )
        for s in rec.stages
    )
    tampered = PipelineTraceRecord(
        kore_id=rec.kore_id,
        overall=rec.overall,
        stages=tampered_stages,
        trace_chain=tuple(s.anchor for s in tampered_stages),
        anchor=rec.anchor,
    )
    assert reporter.verify(tampered) is False


def test_verify_false_on_malformed_anchor():
    reporter = PipelineReporter()
    rec = reporter.build_trace(_obj())
    broken = PipelineTraceRecord(
        kore_id=rec.kore_id,
        overall=rec.overall,
        stages=rec.stages,
        trace_chain=rec.trace_chain,
        anchor="not-a-koreid",
    )
    assert reporter.verify(broken) is False


def test_as_dict_shape():
    rec = PipelineReporter().build_trace(_obj())
    d = rec.as_dict()
    assert d["overall"] == "PASS"
    assert len(d["stages"]) == 6
    assert d["stages"][0]["stage"] == "kore"
    assert d["anchor"] == rec.anchor


# --------------------------------------------- treasury registry integration
def _treasury_with(bank_kore_id):
    from treasury_foundation import MultiEntityTreasury

    t = MultiEntityTreasury()
    t.register_entity("ENT-ACME", name="Acme Trading Ltd", jurisdiction="ZA")
    t.register_account(
        bank_kore_id,
        entity_id="ENT-ACME",
        domain="TREASURY_CORE",
        currency="USD",
    )
    return t


def test_treasury_registered_marks_pass():
    obj = _obj()
    bank_kore_id = obj["account"]["bankKoreId"]
    reporter = PipelineReporter(treasury_registry=_treasury_with(bank_kore_id))
    rec = reporter.build_trace(obj)
    treasury = next(s for s in rec.stages if s.stage == "treasury")
    assert treasury.status is StageStatus.PASS
    assert "ENT-ACME" in treasury.detail
    assert reporter.verify(rec) is True


def test_treasury_unregistered_marks_pending():
    from treasury_foundation import MultiEntityTreasury

    reporter = PipelineReporter(treasury_registry=MultiEntityTreasury())
    rec = reporter.build_trace(_obj())
    treasury = next(s for s in rec.stages if s.stage == "treasury")
    assert treasury.status is StageStatus.PENDING
    assert "not registered" in treasury.detail


def test_treasury_no_registry_stays_pending():
    rec = PipelineReporter().build_trace(_obj())
    treasury = next(s for s in rec.stages if s.stage == "treasury")
    assert treasury.status is StageStatus.PENDING


def test_treasury_not_reached_when_blocked():
    obj = _obj()
    bank_kore_id = obj["account"]["bankKoreId"]
    prov = StaticScreeningProvider(sanctioned_names=["Acme Trading Ltd"])
    reporter = PipelineReporter(
        gate=SettlementPreRoutingGate(screening_provider=prov),
        treasury_registry=_treasury_with(bank_kore_id),
    )
    rec = reporter.build_trace(obj)
    treasury = next(s for s in rec.stages if s.stage == "treasury")
    # even though the account IS registered, a BLOCKED gate short-circuits treasury
    assert treasury.status is StageStatus.BLOCK
    assert "not reached" in treasury.detail

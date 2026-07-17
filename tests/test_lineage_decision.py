"""Tests for event lineage (E020) and decision logging/explainability (E021).

Covers services/shared/event_lineage.py and services/shared/decision_log.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import decision_log as dl  # noqa: E402
import event_lineage as el  # noqa: E402
import koreid  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("AGT", "GOV", {"e": n}, when=FIXED)


# ---- event lineage (E020) -------------------------------------------------


def test_origin_node_roots_at_genesis():
    g = el.LineageGraph(clock=lambda: FIXED)
    n = g.record("ingest", "corr-1")
    assert n.id.startswith("KID-PROV-LINEAGE-")
    assert g.traces_to_genesis(n.id) is True
    assert g.ancestry(n.id) == []


def test_derived_chain_and_ancestry():
    g = el.LineageGraph(clock=lambda: FIXED)
    a = g.record("raw", "c1")
    b = g.record("clean", "c1", sources=[a.id], transform="normalize")
    c = g.record("score", "c1", sources=[b.id], transform="model")
    anc = g.ancestry(c.id)
    assert b.id in anc and a.id in anc
    assert g.traces_to_genesis(c.id) is True
    assert len(g.edges()) == 2


def test_merge_multiple_sources():
    g = el.LineageGraph(clock=lambda: FIXED)
    a = g.record("src-a", "c1")
    b = g.record("src-b", "c1")
    merged = g.record("merge", "c1", sources=[a.id, b.id], transform="join")
    anc = g.ancestry(merged.id)
    assert a.id in anc and b.id in anc


def test_unknown_source_rejected():
    g = el.LineageGraph(clock=lambda: FIXED)
    with pytest.raises(el.LineageError, match="unknown lineage source"):
        g.record(
            "derived", "c1", sources=["KID-PROV-LINEAGE-20260704-deadbeefdeadbeef"]
        )


def test_correlation_grouping():
    g = el.LineageGraph(clock=lambda: FIXED)
    g.record("x", "c1")
    g.record("y", "c1")
    g.record("z", "c2")
    assert len(g.by_correlation("c1")) == 2
    assert len(g.by_correlation("c2")) == 1


def test_lineage_requires_correlation():
    g = el.LineageGraph(clock=lambda: FIXED)
    with pytest.raises(el.LineageError, match="correlation_id"):
        g.record("x", "")


# ---- decision log (E021) --------------------------------------------------


def test_log_and_explain():
    log = dl.DecisionLog(clock=lambda: FIXED)
    actor = _kid("oracle")
    rec = log.log(
        actor,
        "approve-allocation",
        "APPROVED",
        "reputation above threshold and liquidity available",
        "corr-1",
        tier=1,
        inputs={"score": 820},
        policy_refs=["POL-ALLOC-1"],
    )
    assert rec.id.startswith("KID-DEC-DECISION-")
    assert rec.verify() is True
    ex = log.explain(rec.id)
    assert "approve-allocation" in ex["explanation"]
    assert ex["policies_applied"] == ["POL-ALLOC-1"]


def test_rationale_mandatory():
    log = dl.DecisionLog(clock=lambda: FIXED)
    with pytest.raises(dl.DecisionError, match="rationale"):
        log.log(_kid("a"), "act", "OK", "", "corr-1")


def test_tier_bounds_enforced():
    log = dl.DecisionLog(clock=lambda: FIXED)
    with pytest.raises(dl.DecisionError, match="tier"):
        log.log(_kid("a"), "act", "OK", "why", "c1", tier=3)


def test_decision_requires_koreid_actor():
    log = dl.DecisionLog(clock=lambda: FIXED)
    with pytest.raises(koreid.KoreIdError):
        log.log("not-a-koreid", "act", "OK", "why", "c1")


def test_challenge_is_logged_and_linked():
    log = dl.DecisionLog(clock=lambda: FIXED)
    actor = _kid("commander")
    rec = log.log(actor, "reject-payment", "REJECTED", "sanctions hit", "c9", tier=2)
    challenger = _kid("counterparty")
    ch = log.challenge(rec.id, challenger, "false positive on screening")
    assert ch.decision_id == rec.id
    ex = log.explain(rec.id)
    assert len(ex["challenges"]) == 1
    assert ex["challenges"][0]["challenger"] == challenger


def test_challenge_reason_required():
    log = dl.DecisionLog(clock=lambda: FIXED)
    rec = log.log(_kid("a"), "act", "OK", "why", "c1")
    with pytest.raises(dl.DecisionError, match="reason"):
        log.challenge(rec.id, _kid("b"), "")


def test_decision_tamper_detected():
    log = dl.DecisionLog(clock=lambda: FIXED)
    rec = log.log(_kid("a"), "act", "OK", "why", "c1")
    tampered = dl.DecisionRecord(
        id=rec.id,
        actor=rec.actor,
        action="tampered-action",
        tier=rec.tier,
        inputs=rec.inputs,
        policy_refs=rec.policy_refs,
        outcome=rec.outcome,
        rationale=rec.rationale,
        correlation_id=rec.correlation_id,
        at=rec.at,
    )
    assert tampered.verify() is False


def test_by_correlation():
    log = dl.DecisionLog(clock=lambda: FIXED)
    a = _kid("a")
    log.log(a, "act1", "OK", "r1", "shared")
    log.log(a, "act2", "OK", "r2", "shared")
    log.log(a, "act3", "OK", "r3", "other")
    assert len(log.by_correlation("shared")) == 2

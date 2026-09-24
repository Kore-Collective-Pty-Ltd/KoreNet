"""Tests for the orchestrating engine, runbook proposals, and LICK signing."""

from __future__ import annotations

import asyncio

import pytest
from sie.config import get_settings
from sie.engine import IntelligenceEngine
from sie.events import EventPublisher
from sie.persistence import Repository
from sie.security import LickSigner
from sie.upstream import UpstreamClient


def _build_engine():
    settings = get_settings()
    events = EventPublisher(settings)
    upstream = UpstreamClient(settings, events)
    repo = Repository(settings, events)
    signer = LickSigner(settings)
    return IntelligenceEngine(settings, events, upstream, repo, signer), signer


def test_engine_produces_signed_report(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-1", persist=False))
    assert report.outcome is not None
    assert report.reconciliation is not None
    assert report.exceptions is not None
    assert report.sla_forecast is not None
    assert report.liquidity_at_risk is not None
    # LICK signature present and verifiable (dev key allowed in tests).
    assert signer.enabled
    assert report.lick_signature["signature"]


def test_lick_signature_verifies(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-2", persist=False))
    from sie.security import LickSignature

    signable = report.model_dump(
        by_alias=True, exclude={"lick_signature", "generated_at"}
    )
    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig)


def test_runbook_proposals_are_gated(snapshot):
    engine, _ = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-3", persist=False))
    assert report.recommended_runbooks
    for proposal in report.recommended_runbooks:
        assert proposal["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION: ")
        assert proposal["executionTool"] == "runbooks_execute"
        assert proposal["runbookId"] in {
            "RB-SETTLEMENT-RETRY-001",
            "RB-RECONCILIATION-FORCE-001",
            "RB-EXCEPTION-CLEAR-001",
        }

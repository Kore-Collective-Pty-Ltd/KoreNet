"""Unit tests for GlobalPipelinesOrchestrator (shadow-first, fail-closed).

Verifies:
  * every extended domain returns a sealed CycleResult (LICK signature present)
  * money domain (treasury/vault/payroll) is PROPOSE_ONLY and never executes
  * proposals name the gated runbooks + exact confirmation phrase
  * the orchestrator ships un-armed (armed=False) and shadow (live_effect=False)
  * ml_feedback honestly reports SKIPPED/SHADOW when no real feedback loop
  * a missing integration module degrades to SKIPPED, never a fabricated OK
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from korenet_infrastructure.orchestration.globalpipelines_orchestrator import (
    GATED_TREASURY_RUNBOOKS,
    GlobalPipelinesOrchestrator,
)


def _run(coro):
    return asyncio.run(coro)


def test_extended_cycle_returns_all_domains_sealed():
    orch = GlobalPipelinesOrchestrator()
    results = _run(orch.run_extended_cycle_once())
    domains = {r.domain for r in results}
    assert {
        "cards",
        "payment_evidence_ingestion",
        "trading",
        "smart_contracts",
        "ml_feedback",
        "benjii_ecosystem",
        "kcm1",
        "african_deploy",
        "control_plane",
        "treasury_vault_payroll",
    } <= domains
    # Every result must be LICK-sealed (transparent evidence).
    for r in results:
        assert r.lick_signature, f"{r.domain} not sealed"
        assert r.finished_at, f"{r.domain} not finished"


def test_money_domain_is_propose_only_and_never_executes():
    orch = GlobalPipelinesOrchestrator()
    results = _run(orch.run_extended_cycle_once())
    money = next(r for r in results if r.domain == "treasury_vault_payroll")
    assert money.status == "PROPOSE_ONLY"
    # One proposal per gated target; each names its runbook + exact phrase.
    assert money.items_processed == len(GATED_TREASURY_RUNBOOKS)
    joined = " ".join(money.errors)
    for target, runbook_id in GATED_TREASURY_RUNBOOKS.items():
        assert target in joined
        assert runbook_id in joined


def test_ships_unarmed_and_shadow():
    orch = GlobalPipelinesOrchestrator()
    st = orch.status()
    assert st["armed"] is False
    assert st["live_effect"] is False
    assert st["money_domains"] == "PROPOSE_ONLY"


def test_ml_feedback_is_honest_about_the_gap():
    orch = GlobalPipelinesOrchestrator()
    results = _run(orch.run_extended_cycle_once())
    ml = next(r for r in results if r.domain == "ml_feedback")
    # Never fabricates a training run: shadow reports SKIPPED/SHADOW, and if it
    # ever runs it is only under explicit live_effect (not set in tests).
    assert ml.status in ("SKIPPED", "SHADOW", "OK", "WARN")
    if ml.status == "OK":
        # OK only allowed if a real feedback loop actually ran (live_effect).
        assert orch._live_effect is True


def test_missing_module_degrades_to_skipped_not_fabricated():
    orch = GlobalPipelinesOrchestrator()
    r = orch._probe(
        "nonexistent_domain", ["korenet_infrastructure.services.__does_not_exist__"]
    )
    assert r.status == "SKIPPED"
    assert r.items_processed == 0
    assert r.lick_signature


def test_cards_cycle_verifies_existing_issuer_attestations():
    orch = GlobalPipelinesOrchestrator()
    cards = _run(orch._cycle_cards())
    assert cards.status == "WARN"
    assert cards.items_processed > 0
    assert cards.errors[0].startswith("issuer-attested cards ready: ")
    assert cards.errors[0] != (
        f"issuer-attested cards ready: {cards.items_processed}/{cards.items_processed}"
    )
    assert any("cardStatus must be 'activated'" in error for error in cards.errors)
    assert cards.lick_signature


def test_cards_cycle_fails_closed_when_evidence_is_missing(tmp_path: Path):
    orch = GlobalPipelinesOrchestrator(
        card_attestation_path=tmp_path / "missing-card-attestations.json"
    )
    cards = _run(orch._cycle_cards())
    assert cards.status == "ERROR"
    assert cards.items_processed == 0
    assert "card readiness evidence unavailable" in cards.errors[0]
    assert cards.lick_signature


def test_cards_cycle_fails_closed_when_evidence_has_no_cards(tmp_path: Path):
    payload = tmp_path / "card-attestations.json"
    payload.write_text(json.dumps({"cards": []}), encoding="utf-8")
    orch = GlobalPipelinesOrchestrator(card_attestation_path=payload)
    cards = _run(orch._cycle_cards())
    assert cards.status == "ERROR"
    assert cards.items_processed == 0
    assert "contains no card records" in cards.errors[0]
    assert cards.lick_signature


def test_payment_evidence_cycle_is_read_only_and_blocked_without_external_files():
    orch = GlobalPipelinesOrchestrator(payment_evidence_paths={})
    evidence = _run(orch._cycle_payment_evidence_ingestion())
    assert evidence.status == "BLOCKED"
    assert evidence.items_processed >= 5
    assert any("CIS file is not present" in error for error in evidence.errors)
    assert any(
        "bank confirmation file is not present" in error for error in evidence.errors
    )
    assert evidence.lick_signature

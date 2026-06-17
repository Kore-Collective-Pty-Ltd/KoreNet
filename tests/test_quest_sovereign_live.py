"""Tests for live QUEST/sovereign handlers and in-process QuestEngine."""

from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _quest_env(monkeypatch):
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "dev-lick-key-for-quest-tests")
    monkeypatch.setenv("JWT_BEARER", "dev-jwt-for-symbolic-tests")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PRODUCTION", raising=False)


def test_quest_quantum_init_live():
    from korenet_infrastructure.api.quest_sovereign_live import handle_quest_quantum_init

    result = handle_quest_quantum_init({"protocol": "QKD-BB84"})
    assert result["status"] == "OK"
    assert result["phase"] == "QUANTUM_INIT"
    assert result["quest_id"]


def test_quest_sovereign_sync_live():
    from korenet_infrastructure.api.quest_sovereign_live import handle_quest_sovereign_sync

    result = handle_quest_sovereign_sync("ZA", {"quest_id": "QUEST-TEST"})
    assert result["phase"] == "SOVEREIGN_SYNC"
    assert result["nation"] == "ZA"
    assert result["synced"] is True


def test_quest_engine_in_process_activation():
    from korenet_infrastructure.sovereign.quest_engine import get_quest_engine

    engine = get_quest_engine()
    engine.kill_switch_active = False
    engine.armed = True
    report = engine.activate(activated_by="test-runner")
    assert report.phases_completed == len(report.phase_results)
    assert report.phases_completed >= 8
    assert report.status in ("QUEST_LIVE", "PARTIAL", "DEGRADED")


def test_globalpassport_issue_and_revoke(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    id_dir = tmp_path / "data" / "symbolic" / "identities"
    id_dir.mkdir(parents=True)

    import asyncio

    from symbolic.id.koreid_integration import KoreIDIntegration

    koreid = KoreIDIntegration()

    async def _run():
        identity = await koreid.create_identity(owner_id="holder-001", identity_type="individual")
        revoked = await koreid.revoke_identity(identity.identity_id, reason="test")
        return identity, revoked

    identity, revoked = asyncio.run(_run())
    assert identity.identity_id.startswith("ID_")
    assert revoked["status"] == "revoked"
    assert koreid.identities[identity.identity_id].status == "revoked"

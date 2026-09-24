"""Tests for live QUEST/sovereign handlers and in-process QuestEngine."""

from __future__ import annotations

import importlib.util
import os
import secrets
import socket
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def _quest_env(monkeypatch):
    original_connect = socket.socket.connect
    monkeypatch.delenv("PNR_PREFLIGHT_DISABLED", raising=False)
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", secrets.token_hex(32))
    monkeypatch.setenv("JWT_BEARER", "dev-jwt-for-symbolic-tests")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_PRODUCTION", raising=False)
    monkeypatch.setattr(
        socket.socket,
        "connect",
        Mock(
            side_effect=AssertionError(
                "Network access is forbidden in QUEST unit tests"
            )
        ),
    )
    return original_connect


@pytest.fixture
def quest_live(monkeypatch):
    from korenet_infrastructure.services import scaffold_persistence

    monkeypatch.setattr(scaffold_persistence.ScaffoldStore, "_ensure_schema", Mock())
    source = (
        Path(__file__).resolve().parents[1]
        / "korenet_infrastructure/api/quest_sovereign_live.py"
    )
    spec = importlib.util.spec_from_file_location("quest_live_under_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "_PHASE_STORE", Mock())
    monkeypatch.setattr(module, "_LEDGER_STORE", Mock())
    monkeypatch.setattr(module, "pnr_preflight", Mock(return_value={"state": "Armed"}))
    monkeypatch.setattr(module, "lick_sign", Mock(return_value=None))
    return module


def test_quest_gate_delegates_with_correlation(quest_live, monkeypatch):
    preflight = Mock(return_value={"state": "Armed", "killSwitchArmed": False})
    monkeypatch.setattr(quest_live, "pnr_preflight", preflight)

    quest_live._gate("quest.quantum.init")

    preflight.assert_called_once()
    assert preflight.call_args.kwargs["source"] == "quest.quantum.init"
    assert UUID(preflight.call_args.kwargs["correlation_id"]).version == 4


@pytest.mark.parametrize("status_code", [423, 503])
def test_quest_gate_rejection_prevents_handler_work(
    quest_live, monkeypatch, status_code
):
    rejection = HTTPException(status_code=status_code, detail="preflight refused")
    monkeypatch.setattr(quest_live, "pnr_preflight", Mock(side_effect=rejection))
    observability = Mock()
    monkeypatch.setattr(quest_live, "_observability", observability)

    with pytest.raises(HTTPException) as caught:
        quest_live.handle_quest_quantum_init({})

    assert caught.value is rejection
    observability.assert_not_called()
    quest_live._PHASE_STORE.upsert.assert_not_called()
    quest_live._LEDGER_STORE.upsert.assert_not_called()


def test_quest_quantum_init_live(quest_live, monkeypatch):
    observability = Mock()
    observability.get_dashboard.return_value = {"status": "HEALTHY"}
    monkeypatch.setattr(quest_live, "_observability", Mock(return_value=observability))
    monkeypatch.setattr(
        quest_live, "_rail_health_summary", Mock(return_value={"connected_count": 2})
    )

    result = quest_live.handle_quest_quantum_init({"protocol": "QKD-BB84"})
    assert result["status"] == "OK"
    assert result["phase"] == "QUANTUM_INIT"
    assert result["quest_id"]
    assert result["nodes_online"] == 2
    quest_live.pnr_preflight.assert_called_once()
    quest_live._PHASE_STORE.upsert.assert_called_once()


def test_quest_sovereign_sync_live(quest_live, monkeypatch):
    onboarding = Mock()
    onboarding.list_records.return_value = []
    monkeypatch.setattr(quest_live, "_onboarding", Mock(return_value=onboarding))

    result = quest_live.handle_quest_sovereign_sync("ZA", {"quest_id": "QUEST-TEST"})
    assert result["phase"] == "SOVEREIGN_SYNC"
    assert result["nation"] == "ZA"
    assert result["synced"] is True
    onboarding.list_records.assert_called_once_with(country_code="ZA")
    quest_live.pnr_preflight.assert_called_once()
    quest_live._PHASE_STORE.upsert.assert_called_once()


@pytest.fixture
def isolated_engine(monkeypatch):
    from korenet_infrastructure.api import _sovereign_gate
    from korenet_infrastructure.sovereign import quest_engine

    engine = quest_engine.QuestEngine()
    phases = []
    for phase in quest_engine.QUEST_PHASES:
        handler = Mock(
            return_value=quest_engine.QuestPhaseResult(phase=phase, status="COMPLETE")
        )
        monkeypatch.setattr(engine, f"_phase_{phase.lower()}", handler)
        phases.append(handler)
    save = Mock()
    preflight = Mock(return_value={"state": "Armed", "killSwitchArmed": False})
    monkeypatch.setattr(quest_engine, "_save_evidence", save)
    monkeypatch.setattr(_sovereign_gate, "pnr_preflight", preflight)
    return engine, phases, save, preflight


def test_quest_engine_in_process_activation(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    report = engine.activate(activated_by="test-runner")
    assert report.phases_completed == len(report.phase_results) == len(phases) == 8
    assert report.status == "QUEST_LIVE"
    preflight.assert_called_once()
    assert preflight.call_args.kwargs["source"] == "quest.engine.activate"
    assert UUID(preflight.call_args.kwargs["correlation_id"]).version == 4
    for phase in phases:
        phase.assert_called_once_with(report)
    save.assert_called_once_with("quest_activation", report.to_dict())


@pytest.mark.parametrize("status_code", [423, 503])
def test_quest_engine_rejection_prevents_phase_work(isolated_engine, status_code):
    engine, phases, save, preflight = isolated_engine
    preflight.side_effect = HTTPException(
        status_code=status_code, detail="preflight refused"
    )

    report = engine.activate(activated_by="test-runner")

    assert report.status == "BLOCKED_PNR"
    for phase in phases:
        phase.assert_not_called()
    save.assert_not_called()


def test_quest_engine_kill_switch_prevents_preflight_and_phases(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    engine.kill_switch_active = True

    report = engine.activate(activated_by="test-runner")

    assert report.status == "BLOCKED_KILL_SWITCH"
    preflight.assert_not_called()
    for phase in phases:
        phase.assert_not_called()
    save.assert_not_called()


def test_engine_diagnostics_are_read_only_and_expire(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    clock = Mock(return_value=10)
    engine._diagnostic_clock = clock
    engine._diagnostics = Mock()
    engine._diagnostics.run.return_value.to_dict.return_value = {
        "passed": True,
        "run_id": "test-run",
    }

    assert engine.status()["diagnostics"]["status"] == "FAIL"
    result = engine.run_diagnostics()
    assert engine.status()["diagnostics"]["status"] == "PASS"
    assert engine.status()["diagnostics"]["execution_authorized"] is False
    result["passed"] = False
    assert engine.diagnostic_status()["last_result"]["passed"] is True
    clock.return_value = 131
    assert engine.diagnostic_status()["status"] == "FAIL"
    assert not engine.diagnostic_status()["fresh"]
    assert not engine.quest_live
    assert not engine.activation_reports
    preflight.assert_not_called()
    save.assert_not_called()
    for phase in phases:
        phase.assert_not_called()


def test_engine_diagnostic_failure_never_becomes_ready(isolated_engine):
    engine, _, _, _ = isolated_engine
    engine._diagnostics = Mock()
    engine._diagnostics.run.return_value.to_dict.return_value = {"passed": False}
    engine.run_diagnostics()
    assert engine.diagnostic_status()["fresh"] is True
    assert engine.diagnostic_status()["status"] == "FAIL"


def test_engine_event_trigger_preserves_causation(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    engine._diagnostics = Mock()
    engine._diagnostics.run.return_value.to_dict.return_value = {"passed": False}
    engine.handle_diagnostic_event(
        {"eventType": "agent.heartbeat", "messageId": "heartbeat-7"}
    )
    engine._diagnostics.run.assert_called_once_with(
        trigger="event:agent.heartbeat", causation_id="heartbeat-7"
    )
    preflight.assert_not_called()
    save.assert_not_called()
    for phase in phases:
        phase.assert_not_called()


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"eventType": "agent.heartbeat"},
        {"eventType": "diagnostic.failure", "messageId": "output-1"},
    ],
)
def test_engine_rejects_invalid_or_recursive_diagnostic_triggers(
    isolated_engine, event
):
    engine, _, _, _ = isolated_engine
    engine._diagnostics = Mock()
    with pytest.raises(ValueError):
        engine.handle_diagnostic_event(event)
    engine._diagnostics.run.assert_not_called()


def test_engine_runner_exception_invalidates_health_and_fans_out(isolated_engine):
    from services.shared.quest_diagnostics import QuestDiagnostics

    engine, _, save, preflight = isolated_engine
    sink, alert = Mock(), Mock()
    diagnostics = QuestDiagnostics(emit_event=sink, notify_failure=alert)
    diagnostics.run = Mock(side_effect=RuntimeError("runner unavailable"))
    engine._diagnostics = diagnostics
    engine._last_diagnostic = {"passed": True}
    engine._last_diagnostic_at = engine._diagnostic_clock()
    result = engine.run_diagnostics(trigger="schedule")
    assert result["passed"] is False
    assert engine.diagnostic_status()["status"] == "FAIL"
    sink.assert_called_once()
    assert sink.call_args.args[0] == "diagnostic.failure"
    alert.assert_called_once()
    preflight.assert_not_called()
    save.assert_not_called()


def test_engine_scheduler_only_runs_diagnostics_and_stops(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    diagnostics = Mock()
    result = Mock()
    result.to_dict.return_value = {"passed": False}

    def run(**kwargs):
        engine._monitor_stop.set()
        return result

    diagnostics.run.side_effect = run
    engine._diagnostics = diagnostics
    engine.start_monitoring(interval_seconds=1)
    engine._monitor_thread.join(timeout=3)
    assert engine.stop_monitoring()
    diagnostics.run.assert_called_once_with(trigger="schedule", causation_id=None)
    assert not engine.status()["diagnostics"]["monitoring_running"]
    preflight.assert_not_called()
    save.assert_not_called()
    for phase in phases:
        phase.assert_not_called()


def test_engine_monitor_start_respects_kill_switch(isolated_engine):
    engine, _, _, _ = isolated_engine
    engine.kill_switch_active = True
    with pytest.raises(RuntimeError, match="kill switch"):
        engine.start_monitoring()
    assert engine._monitor_thread is None


@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf")])
def test_engine_rejects_invalid_monitor_intervals(isolated_engine, interval):
    engine, _, _, _ = isolated_engine
    with pytest.raises(ValueError):
        engine.start_monitoring(interval_seconds=interval)
    assert engine._monitor_thread is None


def test_engine_monitoring_is_opt_in_and_defaults_fail_closed(isolated_engine):
    engine, phases, save, preflight = isolated_engine
    assert engine._monitor_thread is None
    result = engine.run_diagnostics()
    assert result["passed"] is False
    assert engine.status()["diagnostics"]["status"] == "FAIL"
    assert engine._monitor_thread is None
    preflight.assert_not_called()
    save.assert_not_called()
    for phase in phases:
        phase.assert_not_called()


def test_globalpassport_issue_and_revoke(tmp_path, monkeypatch, _quest_env):
    monkeypatch.chdir(tmp_path)
    id_dir = tmp_path / "data" / "symbolic" / "identities"
    id_dir.mkdir(parents=True)

    import asyncio

    from symbolic.id.koreid_integration import KoreIDIntegration

    koreid = KoreIDIntegration()
    monkeypatch.setattr(koreid.rollback_system, "create_rollback_point", AsyncMock())
    monkeypatch.setattr(koreid.ledger, "record_operation", AsyncMock())

    async def _run():
        identity = await koreid.create_identity(
            owner_id="holder-001", identity_type="individual"
        )
        revoked = await koreid.revoke_identity(identity.identity_id, reason="test")
        return identity, revoked

    with monkeypatch.context() as loop_setup:
        loop_setup.setattr(socket.socket, "connect", _quest_env)
        loop = asyncio.new_event_loop()
    try:
        identity, revoked = loop.run_until_complete(_run())
    finally:
        loop.close()
    assert identity.identity_id.startswith("ID_")
    assert revoked["status"] == "revoked"
    assert koreid.identities[identity.identity_id].status == "revoked"
    assert [
        call.kwargs["operation_type"]
        for call in koreid.ledger.record_operation.await_args_list
    ] == ["identity_creation", "identity_revocation"]

"""Tests for Omega Ultra ecosystem orchestrator."""

from __future__ import annotations

from korenet_infrastructure.orchestration.omega_ultra_ecosystem_orchestrator import (
    OmegaUltraEcosystemOrchestrator,
    OrchestratorConfig,
    build_module_catalog,
    discover_umbrella_modules,
)


def test_discover_umbrella_modules_non_empty() -> None:
    charts = discover_umbrella_modules()
    assert len(charts) >= 100
    assert "deployment-orchestrator" in charts


def test_build_module_catalog_merges_base_and_umbrella() -> None:
    catalog = build_module_catalog()
    assert "korenet-api" in catalog
    assert len(catalog) >= 150


def test_orchestrator_parallel50_repeat5_success(tmp_path) -> None:
    config = OrchestratorConfig(
        parallel=50,
        repeat=5,
        sovereign_stack=True,
        live_deploy=False,
        live_health_checks=False,
        evidence_dir=tmp_path,
        correlation_id="test-corr-001",
    )
    report = OmegaUltraEcosystemOrchestrator(config).run()
    assert report["success"] is True
    assert report["parallel"] == 50
    assert report["repeat"] == 5
    assert report["cycles_completed"] == 5
    assert report["module_count"] >= 150
    preflight = report["sovereign_stack_preflight"]
    assert preflight is not None
    assert len(preflight["phases"]) == 5
    assert [phase["phase"] for phase in preflight["phases"]] == [
        "PNR_PREFLIGHT",
        "SOVEREIGN_DEPLOY",
        "GENESIS",
        "ARMING",
        "AUTONOMY_VERIFY",
    ]
    governance = preflight["governance"]
    assert governance["pnr_preflight_gate"] == {
        "endpoint": "/api/v1/pnr/go-live/status",
        "required_state": "Armed",
        "kill_switch_must_be_armed": False,
        "fail_closed": True,
    }
    assert governance["sentinel"] == {"required_state": "ACTIVE", "armed": True}
    assert governance["gbcc"] == {"required_state": "ACTIVE", "armed": True}
    assert governance["kors"] == {"required_state": "ACTIVE", "armed": True}
    assert governance["global_autonomy_state"] == "ACTIVE"
    evidence_files = list(tmp_path.glob("OMEGA-ULTRA-*.json"))
    assert len(evidence_files) == 1
    assert report["master_lick_signature"]


def test_orchestrator_stops_on_first_failed_cycle(tmp_path, monkeypatch) -> None:
    orch = OmegaUltraEcosystemOrchestrator(
        OrchestratorConfig(parallel=10, repeat=5, evidence_dir=tmp_path)
    )

    def fail_validate(_cycle: int):
        return {"step": "VALIDATE", "success": False, "cycle": 1}

    monkeypatch.setattr(orch, "_step_validate", fail_validate)
    report = orch.run()
    assert report["success"] is False
    assert report["cycles_completed"] == 1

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

import pytest
import yaml
from fastapi.testclient import TestClient

from korenet_infrastructure.orchestration import globalpipelines_service
from korenet_infrastructure.orchestration.globalpipelines_orchestrator import (
    GATED_TREASURY_RUNBOOKS,
    MASTER_TREASURY_REGISTRY_PATH,
    PIPELINE_PROJECT_DOMAIN_MAP_PATH,
    PIPELINE_PROJECT_TREASURY_PROPOSAL_PATH,
    GlobalPipelinesOrchestrator,
)
from korenet_infrastructure.orchestration.globalpipelines_service import (
    _validate_runtime_config,
    app,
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
    assert st["pipeline_project"]["name"] == (
        "Pipeline Project Launch & Operations Runbook"
    )
    assert st["pipeline_project"]["correlation_id"] == (
        "KORENET-GO-LIVE-RECONCILIATION-20260731-GV-BM-001"
    )
    assert st["pipeline_project"]["status"] == "CarriedForward"


def test_pipeline_project_routes_subjects_and_carry_forward_packages():
    orch = GlobalPipelinesOrchestrator()

    assert orch.route_pipeline_subject("payroll") == ("KCM1", "KCM2", "NCD")
    assert orch.route_pipeline_subject("Cards") == ("CRM",)
    assert orch.route_pipeline_subject("Security") == ("Compliance",)
    assert orch.route_pipeline_subject("Trading") == ("Trading",)
    assert orch.route_pipeline_package("payroll_website_korebank_cloud") == (
        "KCM1",
        "KCM2",
        "NCD",
    )
    assert orch.route_pipeline_package(
        "swift_treasury_compliance_security_package"
    ) == ("SWIFT", "Treasury", "Compliance")
    assert orch.route_pipeline_package("pog_package") == ()


def test_pipeline_treasury_mirrors_master_controls_without_execution():
    orch = GlobalPipelinesOrchestrator()
    treasury = orch.status()["pipeline_project"]["treasury"]

    assert treasury == {
        "kore_id": "KORE-PIPELINE-TREASURY-20260805-001",
        "vault_id": "VAULT-PIPELINE-TREASURY-20260805-001",
        "vault_name": "Pipeline Project Treasury Vault",
        "treasury_type": "PERPETUAL_SOVEREIGN_TREASURY",
        "status": "PROPOSED",
        "registration_state": "DECLARED_NOT_INDEPENDENTLY_VERIFIED",
        "master_vault_id": "KORENET-MASTER-VAULT-001",
        "master_vault_sync_status": "PROPOSED_NOT_EXECUTED",
        "execution_enabled": False,
        "movement_executed": False,
    }


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("status",), "ACTIVE", "must remain PROPOSED"),
        (("registrationState",), "VERIFIED", "registrationState"),
        (("masterVaultSync", "status"), "COMPLETED", "must remain unexecuted"),
        (("lifecycle", "initializationStatus"), "INITIALIZED", "must remain unexecuted"),
        (("execution", "enabled"), True, "cannot execute or register"),
        (("balanceEvidence", "amount"), "1.00", "cannot assert a balance"),
    ],
)
def test_pipeline_treasury_proposal_fails_closed_on_unverified_state_claims(
    tmp_path: Path,
    path: tuple[str, ...],
    value,
    message: str,
):
    payload = yaml.safe_load(
        PIPELINE_PROJECT_TREASURY_PROPOSAL_PATH.read_text(encoding="utf-8")
    )
    target = payload
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    invalid_proposal = tmp_path / "pipeline-project-treasury.proposal.yaml"
    invalid_proposal.write_text(yaml.safe_dump(payload), encoding="utf-8")

    with pytest.raises(RuntimeError, match=message):
        GlobalPipelinesOrchestrator(
            pipeline_treasury_proposal_path=invalid_proposal
        )


def test_pipeline_treasury_proposal_fails_closed_on_master_control_drift(
    tmp_path: Path,
):
    master = yaml.safe_load(
        MASTER_TREASURY_REGISTRY_PATH.read_text(encoding="utf-8")
    )
    master["masterTreasury"]["multiSigThreshold"] = 4
    changed_master = tmp_path / "treasury-accounts-global.yaml"
    changed_master.write_text(yaml.safe_dump(master), encoding="utf-8")

    with pytest.raises(RuntimeError, match="multiSigThreshold"):
        GlobalPipelinesOrchestrator(master_treasury_registry_path=changed_master)


def test_pipeline_project_map_fails_closed_on_top_level_security(tmp_path: Path):
    payload = yaml.safe_load(
        PIPELINE_PROJECT_DOMAIN_MAP_PATH.read_text(encoding="utf-8")
    )
    payload["domains"].append("Security")
    invalid_map = tmp_path / "pipeline-project-domain-map.yaml"
    invalid_map.write_text(yaml.safe_dump(payload), encoding="utf-8")

    with pytest.raises(RuntimeError, match="Security under Compliance"):
        GlobalPipelinesOrchestrator(pipeline_project_map_path=invalid_map)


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


def test_payment_evidence_cycle_is_skipped_without_approved_mount():
    orch = GlobalPipelinesOrchestrator(payment_evidence_paths={})
    evidence = _run(orch._cycle_payment_evidence_ingestion())
    assert evidence.status == "SKIPPED"
    assert evidence.items_processed == 0
    assert any(
        "approved read-only evidence mount" in error for error in evidence.errors
    )
    assert evidence.lick_signature


def test_shadow_service_health_and_status_never_arm():
    with TestClient(app) as client:
        health = client.get("/health")
        status = client.get("/api/v1/globalpipelines/status")

    assert health.status_code == 200
    assert health.json()["shadowMode"] is True
    assert health.json()["armed"] is False
    assert status.status_code == 200
    assert status.json()["armed"] is False
    assert status.json()["money_domains"] == "PROPOSE_ONLY"


def test_liveness_responds_while_runtime_initializes(monkeypatch):
    async def blocked_runtime() -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(globalpipelines_service, "_initialize_and_run", blocked_runtime)

    with TestClient(app) as client:
        health = client.get("/health")
        readiness = client.get("/readyz")

    assert health.status_code == 200
    assert health.json()["initializing"] is True
    assert readiness.status_code == 503
    assert readiness.json()["ready"] is False
    assert readiness.json()["initializing"] is True


def test_runtime_initialization_failure_is_reported(monkeypatch):
    reported: list[tuple[str, str]] = []

    class FailingStateStore:
        def __init__(self, *_args, **_kwargs) -> None:
            pass

        async def initialize(self) -> None:
            raise TimeoutError("managed storage unavailable")

        async def close(self) -> None:
            pass

    async def record_error(error: str, correlation_id: str) -> None:
        reported.append((error, correlation_id))

    monkeypatch.setenv(
        "KORENET_PG_CONNECTION_STRING",
        "postgresql://user:pass@server.postgres.database.azure.com/db?sslmode=require",
    )
    monkeypatch.setenv(
        "KORENET_REDIS_URL",
        "rediss://:pass@cache.redis.cache.windows.net:6380/0",
    )
    monkeypatch.setattr(
        globalpipelines_service,
        "AzureManagedPipelineStateStore",
        FailingStateStore,
    )
    monkeypatch.setattr(
        globalpipelines_service.orchestrator,
        "report_runtime_error",
        record_error,
    )

    _run(globalpipelines_service._initialize_and_run())

    assert globalpipelines_service.state_store is None
    assert "managed storage unavailable" in globalpipelines_service.startup_error
    assert len(reported) == 1
    assert reported[0][0] == globalpipelines_service.startup_error


def test_production_service_fails_closed_without_signing_and_eventbus(monkeypatch):
    monkeypatch.setenv("KORENET_ENVIRONMENT", "Production")
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.delenv("TEAMS_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_REDIS_URL", raising=False)

    try:
        _validate_runtime_config()
    except RuntimeError as exc:
        assert "LICK_HMAC_KEY" in str(exc)
        assert "SERVICE_BUS_NAMESPACE_FQDN" in str(exc)
        assert "TEAMS_WEBHOOK_URL" in str(exc)
        assert "KORENET_PG_CONNECTION_STRING" in str(exc)
        assert "KORENET_REDIS_URL" in str(exc)
    else:
        raise AssertionError("production configuration must fail closed")


def test_production_service_accepts_complete_runtime_config(monkeypatch):
    monkeypatch.setenv("KORENET_ENVIRONMENT", "Production")
    monkeypatch.setenv("LICK_HMAC_KEY", "test-only-nonempty-key")
    monkeypatch.setenv(
        "SERVICE_BUS_NAMESPACE_FQDN", "korenet-servicebus.servicebus.windows.net"
    )
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    monkeypatch.setenv(
        "KORENET_PG_CONNECTION_STRING",
        "postgresql://user:pass@server.postgres.database.azure.com/db?sslmode=require",
    )
    monkeypatch.setenv(
        "KORENET_REDIS_URL",
        "rediss://:pass@cache.redis.cache.windows.net:6380/0",
    )

    _validate_runtime_config()


class _RecordingStateStore:
    def __init__(self) -> None:
        self.snapshots: list[dict] = []

    async def persist(self, snapshot: dict) -> None:
        self.snapshots.append(snapshot)


def test_cycle_snapshot_is_persisted_with_governance_metadata():
    store = _RecordingStateStore()
    orch = GlobalPipelinesOrchestrator(state_store=store)
    orch._cycle_count = 1
    results = _run(orch.run_extended_cycle_once())
    _run(orch._persist_results(results))

    assert len(store.snapshots) == 1
    snapshot = store.snapshots[0]
    assert snapshot["eventType"] == "globalpipelines.shadow.state.persisted"
    assert snapshot["correlationId"] == snapshot["causationId"]
    assert snapshot["correlationId"] == results[0].correlation_id
    assert snapshot["shadowMode"] is True
    assert snapshot["armed"] is False
    assert snapshot["moneyDomains"] == "PROPOSE_ONLY"
    assert len(snapshot["results"]) == len(results)

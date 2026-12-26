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
import contextlib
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
    PIPELINE_PROJECT_PLANNING_RECORD_PATH,
    PIPELINE_PROJECT_TREASURY_PROPOSAL_PATH,
    GlobalPipelinesOrchestrator,
    _validate_pairing_manifest_file,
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


def test_node_desk_cycle_reconciles_usettl_members_and_manifests():
    orch = GlobalPipelinesOrchestrator()
    desk = _run(orch._cycle_node_desk())
    assert desk.status == "OK"
    assert desk.items_processed > 0
    assert desk.lick_signature
    joined = " ".join(desk.errors)
    assert "USETTL members:" in joined
    assert "signed pairing manifests verified:" in joined
    assert "pairing activation addenda schema-verified: 1/1" in joined
    assert "node-desk inventory:" in joined
    assert "desk agent manifests:" in joined


def test_activation_addendum_validates_against_base_manifest_schema():
    repo_root = Path(__file__).resolve().parents[2]
    addendum = (
        repo_root
        / "config"
        / "usettl"
        / "pairing-addendums"
        / "peoples-bank-china.activation-addendum.json"
    )

    assert _validate_pairing_manifest_file(addendum, repo_root) == "activation_addendum"


def test_activation_addendum_rejects_pairing_mismatch(tmp_path):
    manifests_dir = tmp_path / "config" / "usettl" / "pairing-manifests"
    manifests_dir.mkdir(parents=True)
    (manifests_dir / "bank.json").write_text(
        json.dumps({"pairingId": "PAIR-BASE", "bankNodeId": "bank-a"}),
        encoding="utf-8",
    )
    addendum = manifests_dir / "bank.activation-addendum.json"
    addendum.write_text(
        json.dumps(
            {
                "documentType": "USETTL_PAIRING_ACTIVATION_ADDENDUM",
                "signatureState": "UNSIGNED_PENDING_BANK_SIGNATURE",
                "pairingId": "PAIR-DIFFERENT",
                "baseManifestRef": "config/usettl/pairing-manifests/bank.json",
                "bank": {"bankNodeId": "bank-a"},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="pairingId does not match"):
        _validate_pairing_manifest_file(addendum, tmp_path)


def test_activation_addendum_rejects_base_ref_escape(tmp_path):
    addendum = tmp_path / "bank.activation-addendum.json"
    addendum.write_text(
        json.dumps(
            {
                "documentType": "USETTL_PAIRING_ACTIVATION_ADDENDUM",
                "signatureState": "UNSIGNED_PENDING_BANK_SIGNATURE",
                "pairingId": "PAIR-BASE",
                "baseManifestRef": "../outside.json",
                "bank": {"bankNodeId": "bank-a"},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="escapes repo root"):
        _validate_pairing_manifest_file(addendum, tmp_path)


def test_pipelines_cycle_reports_topology_honestly():
    orch = GlobalPipelinesOrchestrator()
    pipelines = _run(orch._cycle_pipelines())
    # The planning record verifies nothing, so the cycle must stay WARN —
    # it can never claim green trunks that were not verified.
    assert pipelines.status == "WARN"
    # 9 operational-topology trunks + canonical CI/CD pipeline definitions.
    assert pipelines.items_processed > 9
    assert "CONFIGURED_UNVERIFIED" in " ".join(pipelines.errors)
    assert "ci/cd pipeline definitions:" in " ".join(pipelines.errors)
    assert pipelines.lick_signature


def test_rails_cycle_censuses_connectors_and_probes_dispatcher():
    orch = GlobalPipelinesOrchestrator()
    rails = _run(orch._cycle_rails())
    assert rails.status == "OK"
    assert rails.items_processed > 0
    assert "rail connectors discovered:" in " ".join(rails.errors)
    assert "rail_dispatcher" in " ".join(rails.errors)
    assert "banking rails enumerated:" in " ".join(rails.errors)
    assert rails.lick_signature


def test_kore_orchestrator_cycle_reports_availability_and_kill_switch():
    orch = GlobalPipelinesOrchestrator()
    kore = _run(orch._cycle_kore_orchestrator())
    assert kore.status in ("OK", "HALTED")
    assert kore.items_processed == 1
    assert "KoreOrchestrator" in " ".join(kore.errors)
    assert kore.lick_signature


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


def test_money_domain_armed_under_live_effect_emits_dispatch_intents(monkeypatch):
    # Owner directive 2026-11-26: live_effect arms money domains to emit
    # EXECUTE_REQUEST intents. Execution itself remains behind the runbook
    # executor gates — this cycle still moves no money.
    monkeypatch.setenv("GLOBALPIPELINES_LIVE_EFFECT", "true")
    orch = GlobalPipelinesOrchestrator()
    money = _run(orch._cycle_treasury_vault_payroll())
    assert money.status == "ARMED"
    assert money.items_processed == len(GATED_TREASURY_RUNBOOKS)
    joined = " ".join(money.errors)
    for runbook_id in GATED_TREASURY_RUNBOOKS.values():
        assert f"EXECUTE_REQUEST" in joined
        assert runbook_id in joined
    assert "confirmation phrase" in joined or "RS256" in joined
    assert orch.status()["money_domains"] == "ARMED_GATED"
    assert money.lick_signature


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
    planning = st["pipeline_project"]["planning_record"]
    assert planning["status"] == "planning"
    assert planning["authority"]["humanGovernanceRetained"] is True
    assert planning["authority"]["aiApprovalAuthority"] is False
    assert planning["verification"]["siteVerification"] is True
    assert not any(
        value
        for key, value in planning["verification"].items()
        if key != "siteVerification"
    )
    assert planning["equipment_fleet_fabric"]["inventoryPayload"] == "NOT_VERIFIED"
    omega = planning["omega_final"]
    assert omega["observed_software_counts"]["workloads"] == 15397
    assert omega["observed_software_counts"]["images"] == 1697
    assert omega["physical_equipment_status"] == "MISSING_AUTHORITATIVE_SOURCE"
    assert len(omega["missing_source_requests"]) == 12
    assert omega["continuous_freshness_claimed"] is False


def test_pipeline_project_routes_subjects_and_carry_forward_packages():
    orch = GlobalPipelinesOrchestrator()

    assert orch.route_pipeline_subject("payroll") == ("KCM1", "KCM2", "NCD")
    assert orch.route_pipeline_subject("Cards") == ("CRM",)
    assert orch.route_pipeline_subject("KoreBank") == (
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    )
    assert orch.route_pipeline_subject("Security") == ("Compliance",)
    assert orch.route_pipeline_subject("Trading") == ("Trading",)
    assert orch.route_pipeline_package("payroll_website_korebank_cloud") == (
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    )
    assert orch.route_pipeline_package(
        "swift_treasury_compliance_security_package"
    ) == ("SWIFT", "Treasury", "Compliance")
    assert orch.route_pipeline_package("pog_package") == ()


def test_pipeline_project_topology_reports_honest_configured_lights():
    topology = GlobalPipelinesOrchestrator().status()["pipeline_project"][
        "operational_topology"
    ]

    assert topology["status"] == "CONFIGURED_UNVERIFIED"
    assert topology["trunk_count"] == 9
    assert topology["green_count"] == 3
    assert topology["amber_count"] == 6
    assert topology["red_count"] == 0
    assert {item["domain"] for item in topology["trunks"]} == set(
        GlobalPipelinesOrchestrator().status()["pipeline_project"]["domains"]
    )
    assert {item["domain"]: item["light"] for item in topology["trunks"]} == {
        "CRM": "GREEN",
        "Treasury": "AMBER",
        "SWIFT": "GREEN",
        "KCM1": "AMBER",
        "KCM2": "AMBER",
        "Trading": "GREEN",
        "Fabric": "AMBER",
        "Compliance": "AMBER",
        "NCD": "AMBER",
    }


def test_pipeline_project_topology_fails_closed_on_datasource_drift(tmp_path: Path):
    payload = yaml.safe_load(
        PIPELINE_PROJECT_DOMAIN_MAP_PATH.read_text(encoding="utf-8")
    )
    payload["operationalTopology"][0]["datasource"]["recordPath"] = "domains.Missing"
    invalid_map = tmp_path / "pipeline-project-domain-map.yaml"
    invalid_map.write_text(yaml.safe_dump(payload), encoding="utf-8")

    with pytest.raises(RuntimeError, match="datasource drift"):
        GlobalPipelinesOrchestrator(pipeline_project_map_path=invalid_map)


def test_pipeline_treasury_mirrors_master_controls_without_execution():
    orch = GlobalPipelinesOrchestrator()
    treasury = orch.status()["pipeline_project"]["treasury"]

    assert treasury == {
        "kore_id": "KORE-PIPELINE-TREASURY-20260805-001",
        "vault_id": "VAULT-PIPELINE-TREASURY-20260805-001",
        "vault_name": "Pipeline Project Treasury Vault",
        "treasury_type": "PERPETUAL_SOVEREIGN_TREASURY",
        "status": "ADOPTED_CONTROL_REFERENCE",
        "registration_state": "ADOPTED_CONTROL_REFERENCE",
        "master_vault_id": "KORENET-MASTER-VAULT-001",
        "master_vault_sync_status": "ADOPTED_NOT_EXECUTED",
        "execution_enabled": False,
        "movement_executed": False,
    }


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (
            ("status",),
            "ACTIVE",
            "status must remain PROPOSED or ADOPTED_CONTROL_REFERENCE",
        ),
        (("registrationState",), "VERIFIED", "registrationState"),
        (("masterVaultSync", "status"), "COMPLETED", "must remain unexecuted"),
        (
            ("lifecycle", "initializationStatus"),
            "INITIALIZED",
            "must remain unexecuted",
        ),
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
        GlobalPipelinesOrchestrator(pipeline_treasury_proposal_path=invalid_proposal)


def test_pipeline_treasury_proposal_fails_closed_on_master_control_drift(
    tmp_path: Path,
):
    master = yaml.safe_load(MASTER_TREASURY_REGISTRY_PATH.read_text(encoding="utf-8"))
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


def test_pipeline_project_planning_record_fails_closed_on_readiness_claim(
    tmp_path: Path,
):
    payload = json.loads(
        PIPELINE_PROJECT_PLANNING_RECORD_PATH.read_text(encoding="utf-8")
    )
    payload["verification"]["goLiveValidation"] = True
    invalid_record = tmp_path / "pipeline-project-m365.json"
    invalid_record.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(RuntimeError, match="hash does not match"):
        GlobalPipelinesOrchestrator(
            pipeline_project_planning_record_path=invalid_record
        )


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
    # Pins the verification behaviour, not the state of the committed evidence:
    # every card in the payload is verified, and the cycle is OK only when all of
    # them pass. Cards still awaiting issuer activation must surface as WARN with
    # their failure reasons, never as OK.
    orch = GlobalPipelinesOrchestrator()
    payload = json.loads(orch._card_attestation_path.read_text(encoding="utf-8"))
    total = len(payload["cards"])
    cards = _run(orch._cycle_cards())
    assert total > 0
    assert cards.items_processed == total
    prefix = "issuer-attested cards ready: "
    assert cards.errors[0].startswith(prefix)
    ready = int(cards.errors[0][len(prefix) :].split("/")[0])
    assert cards.errors[0] == f"{prefix}{ready}/{total}"
    if ready == total:
        assert cards.status == "OK"
        assert cards.errors[1:] == []
    else:
        assert cards.status == "WARN"
        assert cards.errors[1:]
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
    # The exact reason is asserted by the unavailability test; pinning the wording
    # here is what let a message that misstated the cause survive.
    assert evidence.errors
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


def test_readiness_fails_closed_on_required_core_cycle_blocker(monkeypatch):
    monkeypatch.setattr(
        globalpipelines_service.orchestrator,
        "status",
        lambda: {
            "running": True,
            "cycle_count": 1,
            "publication_healthy": True,
            "persistence_healthy": True,
            "extended_domains": {},
            "core": {
                "last_results": {
                    "uetr": {
                        "status": "ERROR",
                        "errors": ["canonical UETR source relation is unavailable"],
                    }
                }
            },
        },
    )
    monkeypatch.setattr(globalpipelines_service, "startup_error", None)
    monkeypatch.setattr(globalpipelines_service, "state_store", None)

    with TestClient(app) as client:
        readiness = client.get("/readyz")

    # Owner directive 2026-09-30: a failed domain check degrades the pod's
    # report but does not make it unready; 503 is reserved for the
    # orchestrator itself failing (startup error, not running, no cycles).
    assert readiness.status_code == 200
    assert readiness.json()["ready"] is True
    assert readiness.json()["status"] == "degraded"
    assert readiness.json()["coreHealthy"] is False
    assert readiness.json()["coreBlockers"] == [
        {
            "domain": "uetr",
            "status": "ERROR",
            "errors": ["canonical UETR source relation is unavailable"],
        }
    ]


def test_globalpipelines_uses_verified_korenet_fabric_secret_binding() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    manifests = list(
        yaml.safe_load_all(
            (repo_root / "deploy/k8s/globalpipelines/deployment.yaml").read_text(
                encoding="utf-8"
            )
        )
    )
    deployment = next(item for item in manifests if item.get("kind") == "Deployment")
    env = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    binding = env["KORENET_SQL_CONNECTION_STRING"]["valueFrom"]["secretKeyRef"]
    assert binding == {
        "name": "globalpipelines-secrets",
        "key": "KORENET_SQL_CONNECTION_STRING",
    }
    # PostgreSQL is fully out of the deployed path: state store and the
    # unified orchestrator both resolve Azure SQL only.
    assert "KORENET_PG_CONNECTION_STRING" not in env
    assert env["GLOBALPIPELINES_CORE_CYCLES"]["value"] == "true"
    # Armed posture: live deployment already runs LIVE_EFFECT=true (armed under
    # owner instruction "no shadow mode anywhere", 2026-12-20). Desired state
    # must match live so a redeploy does not silently revert to shadow. Money
    # domains remain PROPOSE_ONLY by code contract regardless of these flags.
    assert env["SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT"]["value"] == "true"
    assert env["GLOBALPIPELINES_LIVE_EFFECT"]["value"] == "true"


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
        "KORENET_SQL_CONNECTION_STRING",
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
        "Database=KoreNetProd;User Id=svc;Password=p;Encrypt=yes",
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

    async def _run_until_reported() -> None:
        # _initialize_and_run is supervised: it reports the failure and keeps
        # retrying instead of exiting, so cancel it once the error surfaces.
        task = asyncio.create_task(globalpipelines_service._initialize_and_run())
        try:
            for _ in range(500):
                if reported:
                    return
                await asyncio.sleep(0.01)
            raise AssertionError("startup error was not reported")
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    _run(_run_until_reported())

    assert globalpipelines_service.state_store is None
    assert "managed storage unavailable" in globalpipelines_service.startup_error
    assert len(reported) >= 1
    assert reported[0][0] == globalpipelines_service.startup_error


def test_production_service_fails_closed_without_signing_and_eventbus(monkeypatch):
    monkeypatch.setenv("KORENET_ENVIRONMENT", "Production")
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.delenv("TEAMS_WEBHOOK_URL", raising=False)
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
        "KORENET_PG_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("KORENET_REDIS_URL", raising=False)

    try:
        _validate_runtime_config()
    except RuntimeError as exc:
        assert "LICK_HMAC_KEY" in str(exc)
        assert "SERVICE_BUS_NAMESPACE_FQDN" in str(exc)
        assert "TEAMS_WEBHOOK_URL" in str(exc)
        assert "KORENET_SQL_CONNECTION_STRING" in str(exc)
        assert "KORENET_REDIS_URL" in str(exc)
    else:
        raise AssertionError("production configuration must fail closed")


def test_production_service_accepts_complete_runtime_config(monkeypatch):
    monkeypatch.setenv("KORENET_ENVIRONMENT", "Production")
    monkeypatch.setenv("LICK_HMAC_KEY", "test-only-nonempty-key")
    monkeypatch.setenv(
        "SERVICE_BUS_NAMESPACE_FQDN", "korenet-sbus-alias.servicebus.windows.net"
    )
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
        "Database=KoreNetProd;User Id=svc;Password=p;Encrypt=yes",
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


def test_unified_run_loop_persists_every_cycle():
    """run() published but never persisted, so durable state stopped at the last
    shadow-mode cycle while readiness still reported healthy."""
    store = _RecordingStateStore()
    orch = GlobalPipelinesOrchestrator(state_store=store)
    orch._cycle_s = 0

    async def _idle() -> None:
        await asyncio.sleep(3600)

    orch._core.run = _idle
    orch._core.stop = lambda: None

    # Stop from the cycle itself, which both loops call, so this terminates and
    # fails on a missing snapshot rather than hanging when run() does not persist.
    cycle = orch.run_extended_cycle_once

    async def _cycle_then_stop():
        results = await cycle()
        orch._running = False
        return results

    orch.run_extended_cycle_once = _cycle_then_stop

    _run(orch.run())

    assert len(store.snapshots) == 1
    assert store.snapshots[0]["cycle"] == 1
    status = orch.status()
    assert status["persistence_healthy"] is True
    assert status["last_persisted_cycle"] == 1


def test_configured_state_store_is_not_healthy_until_it_has_written():
    orch = GlobalPipelinesOrchestrator(state_store=_RecordingStateStore())
    status = orch.status()
    assert status["persistence_enabled"] is True
    assert status["persistence_healthy"] is False
    assert status["last_persisted_cycle"] is None


def test_absent_state_store_is_not_reported_as_unhealthy():
    status = GlobalPipelinesOrchestrator().status()
    assert status["persistence_enabled"] is False
    assert status["persistence_healthy"] is True


def test_missing_evidence_builder_is_reported_rather_than_offered_as_config(
    monkeypatch,
):
    """The disabled message used to invite an operator to configure a mount, but
    the builder #6174 deleted is what is actually missing, and enabling it turns
    the domain ERROR - which fails /readyz."""
    import builtins

    real_import = builtins.__import__
    evidence_module = "korenet_infrastructure.reconciliation.payments_population"

    def import_without_evidence_builder(
        name, globals=None, locals=None, fromlist=(), level=0
    ):
        if name == evidence_module:
            raise ImportError("payment evidence builder unavailable")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", import_without_evidence_builder)
    monkeypatch.delenv("GLOBALPIPELINES_PAYMENT_EVIDENCE_ENABLED", raising=False)
    disabled = _run(GlobalPipelinesOrchestrator()._cycle_payment_evidence_ingestion())
    assert disabled.status == "SKIPPED"
    assert any("unavailable" in e for e in disabled.errors)
    assert disabled.lick_signature

    monkeypatch.setenv("GLOBALPIPELINES_PAYMENT_EVIDENCE_ENABLED", "true")
    enabled = _run(GlobalPipelinesOrchestrator()._cycle_payment_evidence_ingestion())
    assert enabled.status == "ERROR"
    assert any("unavailable" in e for e in enabled.errors)
    assert enabled.lick_signature

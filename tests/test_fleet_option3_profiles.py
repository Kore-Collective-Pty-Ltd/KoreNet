from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = REPO_ROOT / "config" / "fleet" / "service-inventory.option3.yaml"
PROFILES_PATH = REPO_ROOT / "config" / "fleet" / "service-adapter-profiles.option3.yaml"
CONTRACT_PATH = REPO_ROOT / "config" / "fleet" / "hybrid-shared-contract.option3.yaml"
ORCH_AGENTS_PATH = REPO_ROOT / "config" / "fleet" / "orchestration-agents.option3.yaml"


def _read_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_inventory_resolved_for_exchange_dex_banks() -> None:
    inventory = _read_yaml(INVENTORY_PATH)
    services = {svc["key"]: svc for svc in inventory.get("services") or []}

    assert services["exchange"]["host"] == "exchange.korenet.cloud"
    assert services["exchange"]["expected"]["root"] == 302
    assert services["exchange"]["expected"]["health"] == 200

    assert services["dex"]["host"] == "dex.korenet.cloud"
    assert services["dex"]["expected"]["root"] == 302
    assert services["dex"]["expected"]["health"] == 200

    assert services["banks"]["host"] == "banks.korenet.cloud"
    assert services["banks"]["expected"]["root"] == 302
    assert services["banks"]["expected"]["health"] == 200


def test_inventory_has_no_unknown_runtime_expectations() -> None:
    inventory = _read_yaml(INVENTORY_PATH)

    for service in inventory.get("services") or []:
        expected = service.get("expected") or {}
        if expected.get("root") == "n/a":
            continue
        assert expected.get("root") != "unknown", service["key"]
        assert expected.get("health") != "unknown", service["key"]
        assert service.get("namespace") != "unresolved", service["key"]


def test_adapter_profile_registry_is_referenced_by_contract() -> None:
    contract = _read_yaml(CONTRACT_PATH)
    assert (
        contract["references"]["adapterProfiles"]
        == "config/fleet/service-adapter-profiles.option3.yaml"
    )


def test_auth_entrypoint_profile_includes_resolved_redirect_services() -> None:
    profiles = _read_yaml(PROFILES_PATH)
    auth_services = set(profiles["profiles"]["auth-entrypoint"]["services"])

    for service_key in ("banks", "dex", "exchange"):
        assert service_key in auth_services


# ── Orchestration worker + support agents manifest ─────────────────────────────

EXPECTED_ORCH_AGENTS = {
    "LiquidityOracleAgent",
    "LiquidityAgent",
    "CorridorAgent",
    "ChainIndexAgent",
    "SettlementReconciliationAgent",
    "TopologyAgent",
    "HydrationAgent",
    "Orchestrator",
}
EXPECTED_SUPPORT_AGENTS = {"BuilderAgent", "DeployerAgent", "WorkerSwarm"}


def test_orchestration_agents_manifest_declares_expected_agents() -> None:
    manifest = _read_yaml(ORCH_AGENTS_PATH)
    names = {agent["name"] for agent in manifest["agents"]}
    assert EXPECTED_ORCH_AGENTS <= names, EXPECTED_ORCH_AGENTS - names

    support = {agent["name"] for agent in manifest["supportTier"]["agents"]}
    assert EXPECTED_SUPPORT_AGENTS <= support, EXPECTED_SUPPORT_AGENTS - support

    # Benjii Prime is the single orchestration authority.
    assert manifest["orchestrator"]["authority"] == "benjii-prime"


def test_orchestration_state_change_gate_is_non_removable() -> None:
    manifest = _read_yaml(ORCH_AGENTS_PATH)
    gate = manifest["sharedContract"]["stateChangeGate"]
    # The commit/arm gate must never be liftable; this is the core MACHINE LAW invariant.
    assert gate["removable"] is False
    assert gate["pnrPreflight"] == "required"
    assert gate["armIsNotLaunch"] is True
    assert gate["killSwitch"] == "supreme-fail-closed"

    # Compulsory KoreID with quarantine + alert on non-KoreID data.
    assert manifest["sharedContract"]["koreId"] == "compulsory"
    assert manifest["sharedContract"]["onNonKoreId"] == "quarantine-and-alert"

    # Sovereign posture is an identity claim only - it never bypasses the gate.
    assert manifest["sovereignPosture"]["bypassesStateChangeGate"] is False


def test_orchestration_esim_matches_csharp_derive_eid() -> None:
    manifest = _read_yaml(ORCH_AGENTS_PATH)
    esim = manifest["esimContract"]
    assert esim["perAgent"] is True
    assert esim["provisioning"] == "gated"
    # EID derivation string must stay in lockstep with eSIMFleetService.DeriveEID
    # (KoreNet.API): sha256(botId + "korenet-esim-v1")[:32].
    assert esim["eidDerivation"] == "sha256(botId + 'korenet-esim-v1')[:32]"
    assert esim["sovereignPassport"]["sovereignTier"] == "quantum-sovereign"

    # Swarm caps cannot be lifted by scaling out.
    swarm = manifest["supportTier"]["swarmContract"]
    assert swarm["perWorkerGateOverride"] == "forbidden"
    assert swarm["buildToDeployHandoff"] == "gated"
    assert swarm["selfArming"] == "forbidden"

    # Live identity/eSIM provisioning stays gated.
    gated = set(manifest["gatedLiveWiring"])
    assert {"esim-smdp-profile-provisioning", "botid-mint"} <= gated


def test_deployer_agent_does_not_claim_unregistered_runbooks() -> None:
    """DeployerAgent must not advertise deploy runbooks as live capability.

    RB-DEPLOY-ROLLOUT / RB-DEPLOY-ROLLBACK are not registered in the
    runbook-executor, so they are declared as plannedRunbooks with an explicit
    not-yet-registered status - no fabricated live deploy capability.
    """
    manifest = _read_yaml(ORCH_AGENTS_PATH)
    deployer = next(
        a for a in manifest["supportTier"]["agents"] if a["name"] == "DeployerAgent"
    )
    # Must NOT present them as live/registered runbooks.
    assert "runbooks" not in deployer
    assert deployer["runbookStatus"] == "not-yet-registered"
    assert set(deployer["plannedRunbooks"]) == {
        "RB-DEPLOY-ROLLOUT",
        "RB-DEPLOY-ROLLBACK",
    }

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = REPO_ROOT / "Scripts" / "verify_omegafinal_product_fabric.py"
RENDER_PATH = REPO_ROOT / "Scripts" / "render_omegafinal_product_fabric_configmap.py"
CONTRACT_PATH = REPO_ROOT / "services/shared/omegafinal_product_fabric.v1.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verifier = _load_module("omegafinal_verifier", VERIFY_PATH)
renderer = _load_module("omegafinal_renderer", RENDER_PATH)


def _contract():
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def _product(document, key: str):
    return next(product for product in document["products"] if product["key"] == key)


def test_complete_product_fabric_validates() -> None:
    result = verifier.validate(REPO_ROOT)
    assert result == {
        "valid": True,
        "schema": "korenet.omegafinal-product-fabric/v1",
        "products": 14,
        "toggles": 34,
        "trunks": 8,
        "controlRoutes": 14,
        "clientSurfaces": 4,
        "integrations": 24,
        "serviceReferences": 21,
        "observedSoftware": {
            "workloads": 15397,
            "images": 1697,
            "ingresses": 3997,
            "cloudNodes": 981,
            "namespaces": 104,
        },
        "physicalEquipmentStatus": "MISSING_AUTHORITATIVE_SOURCE",
    }


@pytest.mark.parametrize("mode", [None, "omega_full", "unknown", "", 1, {}, []])
def test_unsupported_product_fabric_mode_is_rejected(mode) -> None:
    document = _contract()
    document["mode"] = mode
    with pytest.raises(ValueError, match="unsupported product-fabric mode"):
        verifier.validate(REPO_ROOT, document)


def test_structural_validity_does_not_claim_equipment_readiness() -> None:
    legacy = verifier.validate(REPO_ROOT)
    result = verifier.validate(REPO_ROOT, include_readiness=True)
    assert result == {
        **legacy,
        "validationScope": "STRUCTURAL_ONLY",
        "structuralValid": True,
        "equipmentReady": False,
        "equipmentBlockingReasons": ["MISSING_AUTHORITATIVE_SOURCE"],
    }


def test_cli_reports_equipment_unavailable(monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", [str(VERIFY_PATH), "--repo-root", str(REPO_ROOT)])
    assert verifier.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result == verifier.validate(REPO_ROOT, include_readiness=True)
    assert result["valid"] is True
    assert result["equipmentReady"] is False


def test_missing_product_fabric_mode_is_rejected() -> None:
    document = _contract()
    del document["mode"]
    with pytest.raises(ValueError, match="unsupported product-fabric mode"):
        verifier.validate(REPO_ROOT, document)


@pytest.mark.parametrize("mode", ["OMEGAFINAL", "OMEGA_FULL"])
def test_supported_product_fabric_modes_preserve_validation(mode) -> None:
    document = _contract()
    original = copy.deepcopy(document)
    document["mode"] = mode
    assert verifier.validate(REPO_ROOT, document) == verifier.validate(REPO_ROOT)
    assert document["governance"] == original["governance"]
    assert document["executionMode"] == original["executionMode"]


def test_release_scope_ingress_ownership_is_exclusive() -> None:
    owners = verifier._validate_release_ingress_exclusivity(
        [
            {
                "namespace": "default",
                "name": "banking-portal",
                "hosts": ["korebank.korenet.cloud"],
            },
            {
                "namespace": "default",
                "name": "treasury",
                "hosts": ["treasury.korenet.cloud"],
            },
        ]
    )
    assert owners["korebank.korenet.cloud"] == ["default/banking-portal"]
    assert owners["treasury.korenet.cloud"] == ["default/treasury"]


def test_release_scope_ingress_collision_fails_closed() -> None:
    with pytest.raises(ValueError, match="ingress ownership collision"):
        verifier._validate_release_ingress_exclusivity(
            [
                {
                    "namespace": "default",
                    "name": "banking-portal",
                    "hosts": ["korebank.korenet.cloud"],
                },
                {
                    "namespace": "korenet",
                    "name": "legacy-banking",
                    "hosts": ["korebank.korenet.cloud"],
                },
            ]
        )


def test_human_ui_controls_use_rbac_or_bpm() -> None:
    document = _contract()
    assert document["governance"]["humanUi"] == {
        "runbookGateRequired": False,
        "ordinaryActions": "HUMAN_RBAC",
        "approvalActions": "BPM_APPROVAL",
        "makerCheckerSupported": True,
        "auditRequired": True,
    }
    assert document["governance"]["stateChangeGate"]["scope"] == (
        "AI_AUTOMATION_AND_INFRASTRUCTURE_DEPLOYMENT_ONLY"
    )
    modes = {
        toggle["mode"]
        for product in document["products"]
        for toggle in product["toggles"]
    }
    assert modes == {"STATUS", "HUMAN_RBAC", "BPM_APPROVAL"}


def test_requested_operator_plane_is_human_only() -> None:
    document = _contract()
    assert document["governance"]["operatorAuthority"] == {
        "mode": "HUMAN_ONLY",
        "sovereigntyTier": "QUANTUM_MASTER_SOVEREIGN",
        "humanAuthentication": "ENTRA_RBAC",
        "financialApproval": "BPM_MAKER_CHECKER",
        "aiOperationalAuthority": "NONE",
        "aiWriteAccess": False,
        "aiApprovalParticipation": False,
        "aiExecutionAccess": False,
    }
    plane = document["sharedIntegration"]["humanOperatorPlane"]
    assert set(plane["products"]) == {
        "kcm1",
        "kcm2",
        "crm",
        "treasury",
        "settlement",
        "compliance-security",
    }
    assert set(plane["capabilities"]) == {
        "rails",
        "corridors",
        "toggles",
        "control-panes",
    }
    assert plane["aiActionDisposition"] == "DENY"
    for key in plane["products"]:
        product = _product(document, key)
        for toggle in product["toggles"]:
            if toggle["mode"] != "STATUS":
                assert toggle["autonomous"] is False


def test_ai_authority_drift_fails_closed() -> None:
    document = _contract()
    document["governance"]["operatorAuthority"]["aiWriteAccess"] = True
    with pytest.raises(ValueError, match="human-only"):
        verifier.validate(REPO_ROOT, document)


def test_euroclear_autonomy_or_false_truth_drift_fails_closed() -> None:
    document = _contract()
    euroclear = next(
        item
        for item in document["integrationCatalog"]["providersAndDomains"]
        if item["key"] == "euroclear"
    )
    euroclear["autonomyScope"]["settlementExecution"] = True
    with pytest.raises(ValueError, match="non-executing"):
        verifier.validate(REPO_ROOT, document)

    document = _contract()
    euroclear = next(
        item
        for item in document["integrationCatalog"]["providersAndDomains"]
        if item["key"] == "euroclear"
    )
    euroclear["externalTruthPolicy"] = "INTERNAL_REPORT_ACCEPTED"
    with pytest.raises(ValueError, match="external truth policy"):
        verifier.validate(REPO_ROOT, document)


def test_tier_one_trading_is_multi_asset_and_bpm_controlled() -> None:
    trading = _product(_contract(), "tier-one-trading")
    assert {
        "exchange",
        "dex",
        "stablecoin",
        "crypto",
        "cryptohost",
        "korechain",
        "atomic-settlement",
        "escrow",
        "payments",
        "koreoracle",
    } <= set(trading["serviceRefs"])
    controls = {toggle["key"]: toggle for toggle in trading["toggles"]}
    for key in ("asset-mint", "asset-burn", "cross-chain-bridge", "settlement"):
        assert controls[key]["mode"] == "BPM_APPROVAL"
        assert controls[key]["autonomous"] is False


def test_regulatory_and_provider_catalog_is_evidence_linked() -> None:
    catalog = _contract()["integrationCatalog"]
    entries = {
        item["key"]: item
        for section in ("regulators", "paymentInfrastructure", "providersAndDomains")
        for item in catalog[section]
    }
    assert len(entries) == 24
    assert entries["bankservafrica"]["deploymentRef"] == (
        "korenet/korenet-akskoreneet-bankserv-sa"
    )
    assert entries["infinity-foundation-accounts"]["maturity"] == (
        "CONFIGURED_DOMAIN_ONLY"
    )
    assert entries["vale-liquidity-bridge"]["maturity"] == ("BLOCKED_ROUTE_OR_HEALTH")
    assert entries["abn-amro"]["maturity"] == "BLOCKED_ROUTE_OR_HEALTH"
    assert entries["wells-fargo"]["maturity"] == "BLOCKED_EVIDENCE_INTEGRITY"
    assert entries["ebury"]["maturity"] == "BLOCKED_NO_CONNECTOR"
    assert entries["clearbank"]["maturity"] == "BLOCKED_NO_CONNECTOR"
    assert entries["euroclear"]["maturity"] == "BLOCKED_EVIDENCE_INTEGRITY"
    assert entries["euroclear"]["operatorMode"] == "HUMAN_ONLY"
    assert entries["euroclear"]["executionMode"] == "BPM_APPROVAL"
    assert entries["euroclear"]["autonomous"] is True
    assert entries["euroclear"]["autonomyScope"] == {
        "observability": True,
        "statusPolling": True,
        "evidenceCapture": True,
        "anomalyDetection": True,
        "reconciliationProposals": True,
        "instructionSubmission": False,
        "approvalParticipation": False,
        "settlementExecution": False,
        "custodyTruthPromotion": False,
    }
    for entry in entries.values():
        if entry["maturity"] != "DEPLOYED_INTERNAL":
            assert entry["blockingGaps"]


def test_unknown_service_fails_closed() -> None:
    document = _contract()
    _product(document, "kcm1")["serviceRefs"].append("fabricated-service")
    with pytest.raises(ValueError, match="unknown service"):
        verifier.validate(REPO_ROOT, document)


def test_equipment_and_software_inventory_is_complete_without_fabrication() -> None:
    fabric = _contract()["equipmentAndSoftwareFabric"]
    software = fabric["softwareInventory"]
    assert software["status"] == "OBSERVED_LIVE_SNAPSHOT"
    assert software["counts"]["workloads"] == 15397
    assert software["counts"]["images"] == 1697
    assert software["continuousFreshnessClaimed"] is False

    physical = fabric["physicalEquipment"]
    assert physical["status"] == "MISSING_AUTHORITATIVE_SOURCE"
    assert physical["noFabrication"] is True
    requests = physical["missingSourceRequests"]
    assert len(requests) == 12
    assert all(item["evidenceStatus"] == "NOT_VERIFIED" for item in requests)


def test_physical_equipment_verified_claim_fails_closed() -> None:
    document = _contract()
    document["equipmentAndSoftwareFabric"]["physicalEquipment"][
        "missingSourceRequests"
    ][0]["evidenceStatus"] = "VERIFIED"
    with pytest.raises(ValueError, match="must remain unverified"):
        verifier.validate(REPO_ROOT, document)


def test_autonomous_financial_control_fails_closed() -> None:
    document = _contract()
    mint = next(
        toggle
        for toggle in _product(document, "tier-one-trading")["toggles"]
        if toggle["key"] == "asset-mint"
    )
    mint["autonomous"] = True
    with pytest.raises(ValueError, match="autonomous=false"):
        verifier.validate(REPO_ROOT, document)


def test_trunk_without_fallback_fails_closed() -> None:
    document = _contract()
    document["sharedIntegration"]["transportTrunks"]["bindings"]["graph"][
        "fallback"
    ] = ""
    with pytest.raises(ValueError, match="graph fallback"):
        verifier.validate(REPO_ROOT, document)


def test_control_graph_links_every_gateway_plane_panel_trunk_and_product() -> None:
    document = _contract()
    shared = document["sharedIntegration"]
    graph = shared["controlGraph"]
    routes = graph["routes"]
    assert graph["status"] == "CONTRACT_DEFINED_RUNTIME_EVIDENCE_REQUIRED"
    assert graph["directExecution"] is False
    assert graph["masterControlPlane"] == {
        "id": "apex-elite",
        "childControlPlanes": [
            "koreops",
            "pnr",
            "kors",
            "gbcc",
            "sentinel",
            "watchdog",
        ],
        "authority": "OBSERVE_COORDINATE_PROPOSE",
        "financialExecution": False,
    }
    assert {route["product"] for route in routes} == {
        product["key"] for product in document["products"]
    }
    assert {route["gateway"] for route in routes} == set(shared["gateways"])
    assert {route["controlPlane"] for route in routes} == set(shared["controlPlanes"])
    assert {panel for route in routes for panel in route["panels"]} == set(
        shared["boards"]["requiredPanels"]
    )
    assert {trunk for route in routes for trunk in route["trunks"]} == set(
        shared["transportTrunks"]["required"]
    )


def test_control_graph_orphans_and_signal_drift_fail_closed() -> None:
    document = _contract()
    for route in document["sharedIntegration"]["controlGraph"]["routes"]:
        if route["gateway"] == "api.korenet.cloud":
            route["gateway"] = "mcp-hub"
    with pytest.raises(ValueError, match="gateway.*orphaned"):
        verifier.validate(REPO_ROOT, document)

    document = _contract()
    document["sharedIntegration"]["controlGraph"]["routes"][0]["linkedSignals"] = []
    with pytest.raises(ValueError, match="signals must exactly match"):
        verifier.validate(REPO_ROOT, document)

    document = _contract()
    document["sharedIntegration"]["controlGraph"]["masterControlPlane"][
        "financialExecution"
    ] = True
    with pytest.raises(ValueError, match="master control plane"):
        verifier.validate(REPO_ROOT, document)


def test_deployment_commit_cannot_be_ungated() -> None:
    document = _contract()
    document["sharedIntegration"]["pipeline"]["deploymentCommit"] = "DIRECT"
    with pytest.raises(ValueError, match="deployment commit"):
        verifier.validate(REPO_ROOT, document)


def test_autonomy_is_bpm_gated_and_cluster_monitored() -> None:
    autonomy = _contract()["sharedIntegration"]["autonomyOrchestration"]
    assert autonomy["writeDisposition"] == "BPM_PROCESS_STARTED"
    assert autonomy["directRunbookFromInterface"] is False
    assert autonomy["clusterLifecycle"] == {
        "autostart": "deployment-reconciliation",
        "autoheal": "startup-readiness-liveness-probes",
        "externalRestartController": "denied-for-financial-gateway",
    }
    assert autonomy["evidence"]["deployment"] == "DEPLOYMENT_PENDING"


def test_configmap_render_is_immutable_and_exact() -> None:
    rendered = renderer.render(REPO_ROOT, "default")
    document = _contract()
    assert rendered["kind"] == "ConfigMap"
    assert rendered["metadata"]["name"] == "omegafinal-product-fabric-v1"
    assert rendered["metadata"]["namespace"] == "default"
    assert rendered["immutable"] is True
    assert rendered["metadata"]["annotations"] == {
        "korenet.io/validated-products": "14",
        "korenet.io/validated-trunks": "8",
        "korenet.io/validated-control-routes": "14",
        "korenet.io/software-inventory-sha256": (
            "18c8139e39f90d59c2daebf0416342f9f0a8bfe76dc23953d2661c0d91167ddb"
        ),
        "korenet.io/observed-workloads": "15397",
        "korenet.io/physical-equipment-status": "MISSING_AUTHORITATIVE_SOURCE",
    }
    mounted = json.loads(rendered["data"]["omegafinal_product_fabric.v1.json"])
    assert mounted == document


def test_canonical_registries_reference_product_fabric() -> None:
    expected = "services/shared/omegafinal_product_fabric.v1.json"
    paths = (
        "config/fleet/hybrid-shared-contract.option3.yaml",
        "config/fleet/quantum-sovereign-mesh-topology.option3.yaml",
        "config/fleet/communication-fabric.v777.yaml",
        "config/fleet/sovereign-ecosystem-registry.yaml",
        "config/fleet/portal-ecosystem-registry.yaml",
    )
    for relative in paths:
        document = yaml.safe_load((REPO_ROOT / relative).read_text(encoding="utf-8"))
        references = document["references"]
        assert references["omegaFinalProductFabric"] == expected, relative


def test_adopting_workloads_mount_immutable_product_fabric_configmap() -> None:
    workloads = (
        ("services/crm-portal/k8s.yaml", "Deployment", "crm-portal"),
        ("services/ncd-portal/k8s.yaml", "StatefulSet", "ncd-portal"),
        (
            "services/koretradex-platform/k8s.yaml",
            "Deployment",
            "koretradex-platform",
        ),
    )
    for relative, kind, name in workloads:
        documents = list(
            yaml.safe_load_all((REPO_ROOT / relative).read_text(encoding="utf-8"))
        )
        workload = next(
            document
            for document in documents
            if document.get("kind") == kind
            and document.get("metadata", {}).get("name") == name
        )
        pod = workload["spec"]["template"]["spec"]
        volume = next(
            item
            for item in pod["volumes"]
            if item["name"] == "omegafinal-product-fabric"
        )
        assert volume["configMap"]["name"] == "omegafinal-product-fabric-v1"
        container = next(item for item in pod["containers"] if item["name"] == name)
        env = {item["name"]: item for item in container["env"]}
        assert env["KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH"]["value"] == (
            "/etc/korenet/product-fabric/omegafinal_product_fabric.v1.json"
        )
        mount = next(
            item
            for item in container["volumeMounts"]
            if item["name"] == "omegafinal-product-fabric"
        )
        assert mount["readOnly"] is True

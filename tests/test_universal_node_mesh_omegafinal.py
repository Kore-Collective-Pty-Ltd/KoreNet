import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import yaml


ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Infrastructure" / "blockchain" / "tools" / "render_universal_omegafinal.py"


def load_renderer():
    spec = importlib.util.spec_from_file_location("universal_renderer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_validator_allocation_is_exact_and_unique() -> None:
    allocation = json.loads(
        (ROOT / "config/fleet/universal-validator-regional-allocation.omegafinal.json").read_text()
    )
    regions = allocation["regions"]
    assert sum(region["replicas"] for region in regions) == 77
    assert len(regions) == 38
    assert len({region["region"] for region in regions}) == 38
    assert len({region["cluster"] for region in regions}) == 38
    assert all(region["resourceGroup"] == "korenetprod" for region in regions)
    assert all(region["replicas"] >= 2 for region in regions)


def test_central_template_has_requested_storage_and_node_counts() -> None:
    template = (
        ROOT / "Infrastructure/blockchain/universal-node-mesh-omegafinal.template.yaml"
    ).read_text()
    assert template.count("storage: 16Ti") == 2
    assert "universal-core-dedicated-16tib" in template
    assert "universal-nodes-shared-16tib" in template
    assert "storageClassName: azurefile-csi-premium-zrs-retain" in template
    assert "accessModes: [ReadWriteMany]" in template
    assert "replicas: 1" in template
    assert "replicas: 7" in template
    assert "kind: Ingress" not in template
    assert "readOnlyRootFilesystem: true" in template
    assert "runAsNonRoot: true" in template
    assert "TRANSPORT_VERIFIED_ADAPTER_REQUIRED" in template


def test_validator_runtime_is_fail_closed_topology_module() -> None:
    dockerfile = (ROOT / "Infrastructure/blockchain/Dockerfile.universal-validator").read_text()
    entrypoint = (
        ROOT / "Infrastructure/blockchain/universal-validator-entrypoint.sh"
    ).read_text()
    config = (ROOT / "Infrastructure/blockchain/universal-validator-config.yaml").read_text()
    assert "UniversalBridges.Module.dll" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert "S!exy123" not in dockerfile + entrypoint + config
    assert 'BITCOIN_RPC_PASSWORD is required' in entrypoint
    assert "password_env: BITCOIN_RPC_PASSWORD" in config
    monitor = (
        ROOT / "UniversalBridges.Module/Services/MainnetCatalogMonitorService.cs"
    ).read_text()
    assert "Blocker == 0" not in monitor
    assert "Blocked == 0" in monitor
    assert "Reachable == Declared" in monitor
    assert "Chain identity requires adapter validation" in monitor


def test_renderer_outputs_77_validators_and_reports_mainnet_blockers(tmp_path: Path) -> None:
    renderer = load_renderer()
    args = SimpleNamespace(
        client_id="12345678-1234-4234-8234-123456789abc",
        koreid="KID-NODE-UNIVERSAL-20260822-ABCDEF0123456789",
        image_tag="20260822-test",
        output_dir=tmp_path,
        live_discovery=False,
    )
    report = renderer.render(args)
    assert report["status"] == "BLOCKED"
    assert report["validatorReplicas"] == 77
    assert report["regionalClusters"] == 38
    assert report["declaredMainnets"] == 99
    assert report["requestedMainnets"] == 109
    assert any("requested target is 109" in blocker for blocker in report["blockers"])
    assert any("quorum has no verified RPC endpoint" in blocker for blocker in report["blockers"])
    assert any("hyperledger_besu has no verified RPC endpoint" in blocker for blocker in report["blockers"])
    assert any("uses cluster-local endpoint bitcoin-validator" in blocker for blocker in report["blockers"])

    manifests = sorted(tmp_path.glob("*.yaml"))
    assert len(manifests) == 39
    for manifest in manifests:
        text = manifest.read_text()
        assert re.search(r"__[A-Z0-9_]+__", text) is None
        documents = list(yaml.safe_load_all(text))
        assert documents
        assert all(document.get("apiVersion") and document.get("kind") for document in documents)


def test_regional_template_has_same_governed_fanout_and_no_public_rpc() -> None:
    template = (
        ROOT / "Infrastructure/blockchain/universal-validator-regional.template.yaml"
    ).read_text()
    required = (
        "SERVICE_BUS_NAMESPACE_FQDN",
        "KoreNet__EventHub__FullyQualifiedNamespace",
        "EVENTGRID_TOPIC_ENDPOINT",
        "GRAPH_AGENT_VIA_SENTINEL_EVENTS",
        "CONTROL_PLANE_DOWNSTREAM",
        "KORECHAIN_ENDPOINT",
        "VECTORMESH_ENDPOINT",
        "readOnlyRootFilesystem: true",
        "runAsNonRoot: true",
    )
    assert all(value in template for value in required)
    assert "kind: Ingress" not in template
    assert "LoadBalancer" not in template
    assert "financialAuthority: false" in template


def test_workflow_cannot_deploy_and_runbook_remains_gated() -> None:
    workflow = (
        ROOT / ".github/workflows/universal-node-mesh-omegafinal.yml"
    ).read_text()
    assert "kubectl apply" not in workflow
    assert "helm upgrade" not in workflow
    assert "az aks update" not in workflow
    assert "build-candidates" in workflow
    assert "production-build" in workflow
    assert "ubuntu-latest" not in workflow
    assert workflow.count("runs-on: self-hosted") == 2
    assert "CONFIRM RUNBOOK EXECUTION: RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001" in workflow

    runbook = yaml.safe_load(
        (ROOT / "config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml").read_text()
    )
    assert runbook["registered"] is False
    assert runbook["pnrPreflightRequired"] is True
    assert runbook["financialAuthority"] is False
    assert runbook["intent"]["regionalValidators"]["replicas"] == 77

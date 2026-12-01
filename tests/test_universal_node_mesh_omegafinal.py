import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).parents[1]
SCRIPT = (
    ROOT / "Infrastructure" / "blockchain" / "tools" / "render_universal_omegafinal.py"
)


def load_renderer():
    spec = importlib.util.spec_from_file_location("universal_renderer", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_validator_allocation_is_exact_and_unique() -> None:
    allocation = json.loads(
        (
            ROOT
            / "config/fleet/universal-validator-regional-allocation.omegafinal.json"
        ).read_text()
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
    nodepool = (ROOT / "infra/bicep/universal-core-regional-nodepool.bicep").read_text()
    assert (
        "Microsoft.ContainerService/managedClusters/agentPools@2024-05-01" in nodepool
    )
    assert "korenet.cloud/workload=universal-core:NoSchedule" in nodepool
    assert "enableAutoScaling: true" in nodepool
    assert "runAsNonRoot: true" in template
    assert "TRANSPORT_VERIFIED_ADAPTER_REQUIRED" in template


def test_six_regional_core_groups_are_exact_and_capacity_grounded() -> None:
    allocation = json.loads(
        (
            ROOT / "config/fleet/universal-core-regional-allocation.omegafinal.json"
        ).read_text()
    )
    regions = allocation["regions"]
    assert len(regions) == 6
    assert allocation["totalCoreReplicas"] == 6
    assert allocation["totalUniversalNodeReplicas"] == 42
    assert allocation["totalRequestedStorageTiB"] == 192
    assert len({region["cluster"] for region in regions}) == 6
    assert all(region["workloadIdentityEnabled"] for region in regions)
    assert all(region["premiumZrsFileStorage"] for region in regions)
    dedicated = [region for region in regions if region["requiresDedicatedPool"]]
    assert [region["cluster"] for region in dedicated] == ["akskoreneet-australiaeast"]
    assert dedicated[0]["dedicatedPool"]["name"] == "uvcore"

    template = (
        ROOT / "Infrastructure/blockchain/universal-core-regional.template.yaml"
    ).read_text()
    assert template.count("storage: 16Ti") == 2
    assert "replicas: 1" in template
    assert "replicas: 7" in template
    assert 'requests: { cpu: "1", memory: 2Gi }' in template
    assert "requests: { cpu: 500m, memory: 1Gi }" in template
    assert "kind: Ingress" not in template
    assert "LoadBalancer" not in template
    assert "readOnlyRootFilesystem: true" in template


def test_validator_runtime_is_fail_closed_topology_module() -> None:
    dockerfile = (
        ROOT / "Infrastructure/blockchain/Dockerfile.universal-validator"
    ).read_text()
    entrypoint = (
        ROOT / "Infrastructure/blockchain/universal-validator-entrypoint.sh"
    ).read_text()
    config = (
        ROOT / "Infrastructure/blockchain/universal-validator-config.yaml"
    ).read_text()
    assert "UniversalBridges.Module.dll" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert "S!exy123" not in dockerfile + entrypoint + config
    assert "BITCOIN_RPC_PASSWORD is required" in entrypoint
    assert "password_env: BITCOIN_RPC_PASSWORD" in config
    monitor = (
        ROOT / "UniversalBridges.Module/Services/MainnetCatalogMonitorService.cs"
    ).read_text()
    assert "Blocker == 0" not in monitor
    assert "Blocked == 0" in monitor
    assert "Reachable == Declared" in monitor
    assert "Chain identity requires adapter validation" in monitor


def test_renderer_outputs_77_validators_and_reports_mainnet_blockers(
    tmp_path: Path,
) -> None:
    renderer = load_renderer()
    args = SimpleNamespace(
        client_id="12345678-1234-4234-8234-123456789abc",
        koreid="KID-NODE-UNIVERSAL-20260822-ABCDEF0123456789",
        acr_name="registryname",
        core_image="korenetsacr.azurecr.io/universal-core@sha256:" + "1" * 64,
        node_image="korenetsacr.azurecr.io/universal-node@sha256:" + "2" * 64,
        validator_image="korenetsacr.azurecr.io/universal-validator@sha256:" + "3" * 64,
        output_dir=tmp_path,
        live_discovery=False,
    )
    report = renderer.render(args)
    assert report["status"] == "BLOCKED"
    assert report["validatorReplicas"] == 77
    assert report["regionalClusters"] == 38
    assert report["declaredMainnets"] == 110
    assert report["requestedMainnets"] == 110
    assert report["nativeChainServices"] == 14
    assert report["readyNativeChainServices"] == 0
    assert report["regionalCoreGroups"] == 6
    assert report["regionalCoreReplicas"] == 6
    assert report["regionalUniversalNodeReplicas"] == 42
    assert report["regionalStorageTiB"] == 192
    assert not any("requested target is" in blocker for blocker in report["blockers"])
    assert any(
        "quorum has no verified RPC endpoint" in blocker
        for blocker in report["blockers"]
    )
    assert any(
        "hyperledger_besu has no verified RPC endpoint" in blocker
        for blocker in report["blockers"]
    )
    assert any(
        "uses cluster-local endpoint bitcoin-validator" in blocker
        for blocker in report["blockers"]
    )
    assert any(
        "chain service bitcoin is not ready: ROLLED_OUT_AWAITING_VERIFICATION"
        in blocker
        for blocker in report["blockers"]
    )
    assert any(
        "chain service ethereum is not ready: IMPLEMENTED_AWAITING_VERIFICATION"
        in blocker
        for blocker in report["blockers"]
    )

    manifests = sorted(tmp_path.glob("*.yaml"))
    assert len(manifests) == 45
    for manifest in manifests:
        text = manifest.read_text()
        assert re.search(r"__[A-Z0-9_]+__", text) is None
        documents = list(yaml.safe_load_all(text))
        assert documents
        assert all(
            document.get("apiVersion") and document.get("kind")
            for document in documents
        )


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
    assert "validationMode: ATTESTATION_ONLY" in template
    assert 'CONSENSUS_SIGNING_ENABLED, value: "false"' in template
    assert 'SETTLEMENT_AUTHORITY, value: "false"' in template


def test_universal_nodes_and_settlement_have_separate_authority_layers() -> None:
    node_template = (
        ROOT / "Infrastructure/blockchain/universal-node-mesh-omegafinal.template.yaml"
    ).read_text()
    settlement_values = yaml.safe_load(
        (
            ROOT
            / "Infrastructure/helm/korenet-umbrella/charts/universal-settlement/values.yaml"
        ).read_text()
    )
    settlement_deployment = (
        ROOT
        / "Infrastructure/helm/korenet-umbrella/charts/universal-settlement/templates/deployment.yaml"
    ).read_text()
    settlement_pdb = (
        ROOT
        / "Infrastructure/helm/korenet-umbrella/charts/universal-settlement/templates/poddisruptionbudget.yaml"
    ).read_text()

    assert node_template.count("validationMode: RPC_AND_FINALITY_OBSERVER") == 1
    assert node_template.count("VALIDATION_MODE, value: RPC_AND_FINALITY_OBSERVER") == 2
    assert node_template.count('CONSENSUS_SIGNING_ENABLED, value: "false"') == 2
    assert node_template.count('SETTLEMENT_AUTHORITY, value: "false"') == 2
    assert settlement_values["replicaCount"] == 3
    assert settlement_values["autoscaling"]["minReplicas"] == 3
    assert "validation" not in settlement_values
    env_names = {entry["name"] for entry in settlement_values["env"]}
    assert not env_names.intersection(
        {
            "UNIVERSAL_VALIDATION_MODE",
            "UNIVERSAL_VALIDATION_REQUIRED_QUORUM",
            "UNIVERSAL_VALIDATOR_ENDPOINT",
            "UNIVERSAL_NODE_ENDPOINT",
            "VALIDATOR_CONSENSUS_SIGNING_ALLOWED",
        }
    )
    assert "topology.kubernetes.io/zone" in settlement_deployment
    assert "maxUnavailable: 0" in settlement_deployment
    assert "@{{ .Values.image.digest }}" in settlement_deployment
    assert (
        "minAvailable: {{ .Values.podDisruptionBudget.minAvailable }}" in settlement_pdb
    )


def test_dead_universal_settlement_proxy_is_removed() -> None:
    proxy = ROOT / "KoreNet.API/Services/Interfaces/IUniversalSettlementService.cs"
    assert not proxy.exists()


def test_supersonic_profiles_are_runtime_enforced_throughout() -> None:
    runtime = (ROOT / "UniversalBridges.Module/Program.cs").read_text()
    central = (
        ROOT / "Infrastructure/blockchain/universal-node-mesh-omegafinal.template.yaml"
    ).read_text()
    regional_core = (
        ROOT / "Infrastructure/blockchain/universal-core-regional.template.yaml"
    ).read_text()
    validators = (
        ROOT / "Infrastructure/blockchain/universal-validator-regional.template.yaml"
    ).read_text()
    profiles = yaml.safe_load(
        (ROOT / "config/fleet/universal-node-runtime.omegafinal.yaml").read_text()
    )["supersonic"]

    assert '"universal-core" => "CORE_ARCHIVE"' in runtime
    assert '"universal-node" => "RPC_FINALITY"' in runtime
    assert '"universal-validator" => "ATTESTATION"' in runtime
    assert 'missing.Add("SUPERSONIC_ENABLED")' in runtime
    assert 'missing.Add("SUPERSONIC_PROFILE")' in runtime
    assert 'missing.Add("SUPERSONIC_PARALLELISM")' in runtime
    assert 'missing.Add("SUPERSONIC_CACHE_MIB")' in runtime
    for template in (central, regional_core):
        assert template.count('SUPERSONIC_ENABLED, value: "true"') == 2
        assert "SUPERSONIC_PROFILE, value: __CORE_SUPERSONIC_PROFILE__" in template
        assert "SUPERSONIC_PROFILE, value: __NODE_SUPERSONIC_PROFILE__" in template
    assert validators.count('SUPERSONIC_ENABLED, value: "true"') == 1
    assert "SUPERSONIC_PROFILE, value: __VALIDATOR_SUPERSONIC_PROFILE__" in validators
    assert profiles["universalCore"]["profile"] == "CORE_ARCHIVE"
    assert profiles["universalNode"]["profile"] == "RPC_FINALITY"
    assert profiles["universalValidator"]["profile"] == "ATTESTATION"


def test_workflow_cannot_deploy_and_runbook_remains_gated() -> None:
    workflow = (
        ROOT / ".github/workflows/universal-node-mesh-omegafinal.yml"
    ).read_text()
    assert "kubectl apply" not in workflow
    assert "helm upgrade" not in workflow
    assert "az aks update" not in workflow
    assert "build-candidates" in workflow
    assert "inputs.imageTag" not in workflow
    assert "SOURCE_REVISION: ${{ github.sha }}" in workflow
    assert "az acr manifest show-metadata" not in workflow
    assert "az acr task show-run" in workflow
    assert "build_and_wait korebtc-node Dockerfile ." in workflow
    assert "UNIVERSAL_CORE_RUN_ID" in workflow
    assert "UNIVERSAL_NODE_RUN_ID" in workflow
    assert "UNIVERSAL_VALIDATOR_RUN_ID" in workflow
    assert "BITCOIN_RUN_ID" in workflow
    assert "actions/upload-artifact@v4" in workflow
    assert "sha256sum" not in workflow
    assert "Get-FileHash" not in workflow
    assert "hashlib" not in workflow
    assert "ACR_NAME: ${{ vars.ACR_NAME }}" in workflow
    assert (
        "ACR_BUILD_TIMEOUT_SECONDS: ${{ vars.UNIVERSAL_MESH_ACR_BUILD_TIMEOUT_SECONDS }}"
        in workflow
    )
    assert "--no-logs" in workflow
    assert "--no-wait" in workflow
    assert "--query runId" not in workflow
    assert "Queued a build with ID:" in workflow
    assert '[[ "${run_id}" =~ ^[A-Za-z0-9]+$ ]]' in workflow
    assert "git archive --format=tar HEAD" in workflow
    dotnet_context = workflow.split("git archive --format=tar HEAD --", 1)[1]
    dotnet_context = dotnet_context.split('tar -xf - -C "${DOTNET_CONTEXT}"', 1)[0]
    for required in (
        "UniversalBridges.Module",
        "Common.Fabric",
        "KoreBridge.Module",
        "KoreNet.Common",
        "src/KoreNet.Messaging",
        "Fabric.Data",
        "RailSync.Contracts",
        "Directory.Build.props",
        "Directory.Build.targets",
        "Directory.Packages.props",
        "global.json",
    ):
        assert required in dotnet_context.split()
    assert "Fabric.Data/Protos" not in dotnet_context
    assert 'pushd "${DOTNET_CONTEXT}"' in workflow
    assert 'pushd "${BITCOIN_CONTEXT}"' in workflow
    assert "git archive --format=tar HEAD -- Infrastructure/docker/kbtcnode" in workflow
    assert "build_and_wait korebtc-node Dockerfile ." in workflow
    assert (
        "build_and_wait korebtc-node Dockerfile Infrastructure/docker/kbtcnode"
        not in workflow
    )
    assert "az acr task show-run" in workflow
    assert "buildRuns" in workflow
    assert "ACR_RUNS_PATH" in workflow
    assert "az acr build --registry" not in workflow
    assert '[[ "${digest}" =~ ^sha256:[a-f0-9]{64}$ ]]' in workflow
    assert 'test "${remote_repository}" = "${repository}"' in workflow
    assert 'test "${remote_tag}" = "${SOURCE_REVISION}"' in workflow
    assert 'test "${status}" = Succeeded' in workflow
    assert "record-receipt" in workflow
    assert "json.dumps(receipt" in workflow
    assert 'printf \'{"sourceRevision"' not in workflow
    assert "environment: ${{ vars.UNIVERSAL_MESH_BUILD_ENVIRONMENT }}" in workflow
    assert "environment: production-build" not in workflow
    assert (
        "Infrastructure/helm/korenet-umbrella/charts/universal-settlement/**"
        in workflow
    )
    # The 2026-09-30 self-hosted reroute was reverted; GitHub-hosted is the
    # default runner posture (control-plane contract github-hosted-default).
    assert "self-hosted" not in workflow
    assert workflow.count("runs-on: ubuntu-latest") == 2
    assert "universal-core-regional-nodepool.bicep" in workflow
    assert (
        "CONFIRM RUNBOOK EXECUTION: RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001" in workflow
    )

    runbook = yaml.safe_load(
        (
            ROOT / "config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml"
        ).read_text()
    )
    assert runbook["registered"] is False
    assert runbook["pnrPreflightRequired"] is True
    assert runbook["financialAuthority"] is False
    assert runbook["intent"]["regionalValidators"]["replicas"] == 77
    assert runbook["intent"]["regionalCoreGroups"]["groups"] == 6
    assert runbook["intent"]["regionalCoreGroups"]["coreNodes"] == 6
    assert runbook["intent"]["regionalCoreGroups"]["universalNodes"] == 42
    assert runbook["intent"]["regionalCoreGroups"]["totalStorage"] == "192Ti"
    assert any(
        "receive no private keys" in invariant
        and "existing non-exportable Key Vault signer/deployer binding" in invariant
        for invariant in runbook["invariants"]
    )
    assert runbook["phases"][3]["gate"] == (
        "all four images pass vulnerability and startup checks"
    )


def test_universal_runtime_images_require_injected_configuration() -> None:
    dockerfiles = [
        ROOT / "Infrastructure/docker/Dockerfile.universal-core",
        ROOT / "Infrastructure/docker/Dockerfile.universal-node",
        ROOT / "Infrastructure/blockchain/Dockerfile.universal-validator",
    ]
    contents = [path.read_text() for path in dockerfiles]
    prohibited = (
        "_RPC_URL=",
        "_WS_URL=",
        "SUPERSONIC_SYNC=",
        "_FAST_SYNC=",
        "MULTI_CHAIN_SYNC=",
        "/v2/demo",
    )
    assert all(value not in content for content in contents for value in prohibited)
    assert all("USER 10001:10001" in content for content in contents)
    assert all("addgroup" not in content for content in contents)
    assert all("adduser" not in content for content in contents)
    assert "ENV NODE_ROLE=universal-core" in contents[0]
    assert "ENV NODE_ROLE=universal-node" in contents[1]
    assert "ENV NODE_ROLE=universal-validator" in contents[2]


def test_renderer_uses_remote_digests_and_configured_runtime_values() -> None:
    renderer = (
        ROOT / "Infrastructure/blockchain/tools/render_universal_omegafinal.py"
    ).read_text()
    runtime = yaml.safe_load(
        (ROOT / "config/fleet/universal-node-runtime.omegafinal.yaml").read_text()
    )
    templates = "\n".join(
        (ROOT / path).read_text()
        for path in (
            "Infrastructure/blockchain/universal-node-mesh-omegafinal.template.yaml",
            "Infrastructure/blockchain/universal-core-regional.template.yaml",
            "Infrastructure/blockchain/universal-validator-regional.template.yaml",
        )
    )

    assert runtime["schema"] == "korenet.universal-node-runtime/v1"
    assert runtime["registry"] == {
        "environmentVariable": "ACR_NAME",
        "requireRemoteDigest": True,
    }
    assert "--core-image" in renderer
    assert "--node-image" in renderer
    assert "--validator-image" in renderer
    assert "--acr-name" in renderer
    assert '"--query", "loginServer"' in renderer
    assert "if registry != login_server" in renderer
    assert "--image-tag" not in renderer
    assert (
        "validate_live_images(args.acr_name, (args.core_image, args.node_image, args.validator_image))"
        in renderer
    )
    assert "__UNIVERSAL_IMAGE_TAG__" not in templates
    assert "korenetsacr.azurecr.io/universal-core:" not in templates
    assert "korenetsacr.azurecr.io/universal-node:" not in templates
    assert "korenetsacr.azurecr.io/universal-validator:" not in templates
    assert "korenetsacr.azurecr.io" not in renderer
    for literal in runtime["endpoints"].values():
        assert str(literal) not in templates


def test_native_chain_services_are_explicit_and_fail_closed() -> None:
    catalogue = yaml.safe_load(
        (ROOT / "config/fleet/universal-chain-services.omegafinal.yaml").read_text()
    )
    services = {service["chain"]: service for service in catalogue["services"]}
    assert catalogue["mode"] == "FAIL_CLOSED"
    assert set(services) == {
        "bitcoin",
        "ethereum",
        "korechain",
        "binance_smart_chain",
        "polygon",
        "tron",
        "avalanche",
        "arbitrum_one",
        "solana",
        "cardano",
        "ripple",
        "polkadot",
        "quorum",
        "hyperledger_besu",
    }
    assert services["bitcoin"]["role"] == "FULL_RPC_NODE"
    assert services["bitcoin"]["consensusSigning"] is False
    assert services["bitcoin"]["privateKeyRequired"] is False
    assert services["bitcoin"]["publicKeyBinding"] == {
        "kubernetesSecret": "kbtcnode-federation",
        "fields": ["KOREBTC_FEDERATION_PUBKEYS", "KOREBTC_FEDERATION_THRESHOLD"],
    }
    assert services["bitcoin"]["status"] == "ROLLED_OUT_AWAITING_VERIFICATION"
    assert services["bitcoin"]["buildRunId"] == "df5ry"
    assert services["bitcoin"]["receiptWorkflowRunId"] == 33329894546
    assert services["bitcoin"]["imageReference"] == (
        "korenetsacr.azurecr.io/korebtc-node@"
        "sha256:2f660dd3595a565c92ab90510b432fc32a31ca0e007674212801406931ca9ee4"
    )
    assert services["ethereum"]["status"] == "IMPLEMENTED_AWAITING_VERIFICATION"
    assert services["ethereum"]["implementationPath"] == (
        "Infrastructure/helm/korenet-umbrella/charts/ethereum-node"
    )
    assert services["korechain"]["role"] == "NATIVE_AUTHORITY_NODE"
    assert services["korechain"]["privateKeyRequired"] is True
    assert services["korechain"]["keyCustody"] == {
        "status": "EXISTING_KEYVAULT_BINDING_VERIFIED",
        "privateKeyExportAllowed": False,
        "keyVaultName": "koreconfigsa",
        "secretProviderClass": "korechain-besu-kv",
        "kubernetesSecret": "korechain-besu-keys",
        "objectNames": ["KORECHAIN-SIGNER-KEY", "KORECHAIN-DEPLOYER-KEY"],
        "workloadIdentityServiceAccount": "korechain-besu",
    }
    assert services["korechain"]["status"] == "IMPLEMENTED_AWAITING_VERIFICATION"
    assert all(
        service["privateKeyRequired"] is False
        for service in services.values()
        if service["consensusSigning"] is False
    )
    assert all(service["status"] != "READY" for service in services.values())


def test_bitcoin_chart_injects_existing_federation_secret() -> None:
    chart = ROOT / "Infrastructure/helm/korenet-umbrella/charts/bitcoin-node"
    values = yaml.safe_load((chart / "values.yaml").read_text())
    template = (chart / "templates/deployment.yaml").read_text()

    assert values["bitcoin"]["federationSecret"] == "korebtc-federation"
    assert values["bitcoin"]["federationPubkeysKey"] == "KOREBTC_FEDERATION_PUBKEYS"
    assert values["bitcoin"]["federationThresholdKey"] == "KOREBTC_FEDERATION_THRESHOLD"
    assert "name: KOREBTC_FEDERATION_PUBKEYS" in template
    assert "name: KOREBTC_FEDERATION_THRESHOLD" in template
    assert "bitcoin.federationSecret" in template
    assert "valueFrom:" in template


def test_bitcoin_candidate_uses_upstream_release_manifest_without_embedded_hash() -> (
    None
):
    dockerfile = (ROOT / "Infrastructure/docker/kbtcnode/Dockerfile").read_text()
    assert "SHA256SUMS.selected" in dockerfile
    assert 'grep "  ${BITCOIN_ARCHIVE}$"' in dockerfile
    assert "sha256sum --check --status SHA256SUMS.selected" in dockerfile
    assert "mkdir -p /usr/local/bitcoin/bin" in dockerfile
    assert "BITCOIN_SHA256=" not in dockerfile
    assert "4f2cdb3b012edab" not in dockerfile


def test_bitcoin_chart_uses_verified_immutable_candidate() -> None:
    # e28706c552 retired the purged korebtc-node image for upstream
    # bitcoin/bitcoin:27.0; this is Docker Hub's multi-arch index digest for it.
    expected_digest = (
        "sha256:bf3748000b46aa9515f856326abbe61ce9f4f7af2ebf9da38930974323634f30"
    )
    paths = (
        "Infrastructure/helm/korenet-umbrella/charts/bitcoin-node/values.yaml",
        "Infrastructure/helm/korenet-umbrella/values-prod.yaml",
        "Infrastructure/helm/korenet-umbrella/values-eastus.yaml",
    )
    for path in paths:
        values = yaml.safe_load((ROOT / path).read_text())
        image = (
            values["image"]
            if path.endswith("charts/bitcoin-node/values.yaml")
            else values["bitcoin-node"]["image"]
        )
        assert image["repository"] == "bitcoin/bitcoin"
        assert image["tag"] == "27.0"
        assert image["digest"] == expected_digest

    template = (
        ROOT
        / "Infrastructure/helm/korenet-umbrella/charts/bitcoin-node/templates/deployment.yaml"
    ).read_text()
    assert "@{{ .Values.image.digest }}" in template


def test_live_image_validation_binds_references_to_remote_registry(monkeypatch) -> None:
    renderer = load_renderer()
    digest = "sha256:" + "a" * 64
    calls: list[list[str]] = []

    def run(command, **_kwargs):
        calls.append(command)
        if command[2:4] == ["show", "--name"]:
            return SimpleNamespace(returncode=0, stdout="trusted.azurecr.io\n")
        return SimpleNamespace(returncode=0, stdout=f"{digest}\n")

    monkeypatch.setattr(renderer, "azure_cli", lambda: "az")
    monkeypatch.setattr(renderer.subprocess, "run", run)

    references = tuple(
        f"trusted.azurecr.io/{repository}@{digest}"
        for repository in ("universal-core", "universal-node", "universal-validator")
    )
    assert renderer.validate_live_images("trusted", references) == []
    assert len(calls) == 4

    calls.clear()
    mismatched = tuple(
        reference.replace("trusted.azurecr.io", "other.azurecr.io")
        for reference in references
    )
    blockers = renderer.validate_live_images("trusted", mismatched)
    assert len(blockers) == 3
    assert all("does not match trusted" in blocker for blocker in blockers)
    assert len(calls) == 1

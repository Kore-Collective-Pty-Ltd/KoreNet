import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
K8S = ROOT / "deploy" / "k8s"


def _load_tier_one_rollout_runbook():
    path = ROOT / "Scripts" / "rb_tier_one_trading_rollout_001.py"
    spec = importlib.util.spec_from_file_location("tier_one_rollout", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_omegafinal_manifests_have_no_identity_or_digest_placeholders() -> None:
    paths = (
        K8S / "globalpipelines" / "deployment.yaml",
        K8S / "tier-one-trading" / "deployment.yaml",
        K8S / "mcp-readonly-fleet.yaml",
        K8S / "mcp-brain-layer.yaml",
    )
    source = "\n".join(path.read_text(encoding="utf-8") for path in paths)

    assert "REPLACE_WITH_APPROVED_DIGEST" not in source
    assert "${MCP_BRAIN_CLIENT_ID}" not in source

    # tier-one-trading is a reviewed template: its workload-identity client ID
    # is injected only by Scripts/rb_tier_one_trading_rollout_001.py from the
    # approved workloadIdentityClientId parameter (#7023). That single gated
    # token is the only identity placeholder permitted; every other manifest
    # must carry none.
    runbook = _load_tier_one_rollout_runbook()
    gated = runbook.CLIENT_ID_PLACEHOLDER
    tier_one = (K8S / "tier-one-trading" / "deployment.yaml").read_text(
        encoding="utf-8"
    )
    others = "\n".join(
        path.read_text(encoding="utf-8")
        for path in paths
        if path != K8S / "tier-one-trading" / "deployment.yaml"
    )
    assert not re.search(r"REPLACE_WITH_[A-Z0-9_]+CLIENT_ID", others)
    assert set(re.findall(r"REPLACE_WITH_[A-Z0-9_]+", tier_one)) == {gated}
    assert tier_one.count(gated) == 2

    documents = [doc for doc in yaml.safe_load_all(tier_one) if doc]
    by_kind = {doc["kind"]: doc for doc in documents}
    assert by_kind["SecretProviderClass"]["spec"]["parameters"]["clientID"] == gated
    assert (
        by_kind["ServiceAccount"]["metadata"]["annotations"][
            "azure.workload.identity/client-id"
        ]
        == gated
    )

    image = "korenetsacr.azurecr.io/korenet/tier-one-trading@sha256:" + "a" * 64
    client_id = "11111111-1111-4111-8111-111111111111"
    rendered = runbook.render_manifest(tier_one, image, client_id)
    assert "REPLACE_WITH_" not in rendered
    assert rendered.count(client_id) == 2
    with pytest.raises(ValueError):
        runbook.render_manifest(tier_one.replace(gated, client_id, 1), image, client_id)
    assert not runbook.CLIENT_ID_RE.fullmatch(gated)


def test_mcp_images_are_immutable_and_identity_is_pinned() -> None:
    readonly = (K8S / "mcp-readonly-fleet.yaml").read_text(encoding="utf-8")
    brain = (K8S / "mcp-brain-layer.yaml").read_text(encoding="utf-8")

    readonly_images = re.findall(
        r'image: "?(korenetsacr\.azurecr\.io/mcp/[^\s"]+)"?', readonly
    )
    brain_images = re.findall(
        r'image: "?(korenetsacr\.azurecr\.io/mcp/[^\s"]+)"?', brain
    )

    assert len(readonly_images) == 26
    assert len(brain_images) >= 10
    assert all("@sha256:" in image for image in readonly_images)
    assert all("@sha256:" in image for image in brain_images)
    assert (
        'azure.workload.identity/client-id: "ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72"'
        in readonly
    )
    assert brain.count("ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72") >= 3


@pytest.mark.parametrize(
    "create,automount", [(True, True), (True, False), (False, False)]
)
def test_ledger_truth_chart_service_account_matches_deployment(create, automount):
    helm = shutil.which("helm")
    if helm is None:
        pytest.skip("Helm is required for chart render validation")
    chart = (
        ROOT
        / "Infrastructure"
        / "helm"
        / "korenet-umbrella"
        / "charts"
        / "ledger-truth"
    )
    rendered = subprocess.run(
        [
            helm,
            "template",
            "audit-ledger",
            str(chart),
            "--set",
            f"serviceAccount.create={str(create).lower()}",
            "--set",
            f"serviceAccount.automount={str(automount).lower()}",
            "--set",
            "serviceAccount.name=ledger-truth-audit",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    documents = [
        document for document in yaml.safe_load_all(rendered.stdout) if document
    ]
    ingresses = [document for document in documents if document["kind"] == "Ingress"]
    assert len(ingresses) == 2
    assert all(
        document["apiVersion"] == "networking.k8s.io/v1" for document in ingresses
    )
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    assert (
        deployment["spec"]["template"]["spec"]["serviceAccountName"]
        == "ledger-truth-audit"
    )
    accounts = [
        document for document in documents if document["kind"] == "ServiceAccount"
    ]
    assert len(accounts) == int(create)
    if create:
        assert accounts[0]["metadata"]["name"] == "ledger-truth-audit"
        assert accounts[0]["automountServiceAccountToken"] is automount
    assert not any(
        document["kind"] in ("Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding")
        for document in documents
    )

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
K8S = ROOT / "deploy" / "k8s"


def test_omegafinal_manifests_have_no_identity_or_digest_placeholders() -> None:
    paths = (
        K8S / "globalpipelines" / "deployment.yaml",
        K8S / "tier-one-trading" / "deployment.yaml",
        K8S / "mcp-readonly-fleet.yaml",
        K8S / "mcp-brain-layer.yaml",
    )
    source = "\n".join(path.read_text(encoding="utf-8") for path in paths)

    assert "REPLACE_WITH_APPROVED_DIGEST" not in source
    assert not re.search(r"REPLACE_WITH_[A-Z0-9_]+CLIENT_ID", source)
    assert "${MCP_BRAIN_CLIENT_ID}" not in source


def test_mcp_images_are_immutable_and_identity_is_pinned() -> None:
    readonly = (K8S / "mcp-readonly-fleet.yaml").read_text(encoding="utf-8")
    brain = (K8S / "mcp-brain-layer.yaml").read_text(encoding="utf-8")

    readonly_images = re.findall(
        r'image: "(korenetsacr\.azurecr\.io/mcp/[^\"]+)"', readonly
    )
    brain_images = re.findall(r'image: "(korenetsacr\.azurecr\.io/mcp/[^\"]+)"', brain)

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

import re
from pathlib import Path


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

    readonly_images = re.findall(r'image: "(korenetsacr\.azurecr\.io/mcp/[^\"]+)"', readonly)
    brain_images = re.findall(r'image: "(korenetsacr\.azurecr\.io/mcp/[^\"]+)"', brain)

    assert len(readonly_images) == 26
    assert len(brain_images) >= 10
    assert all("@sha256:" in image for image in readonly_images)
    assert all("@sha256:" in image for image in brain_images)
    assert 'azure.workload.identity/client-id: "ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72"' in readonly
    assert brain.count("ec1afaf7-4fd5-4fb3-95e4-4d1fada2ab72") >= 3
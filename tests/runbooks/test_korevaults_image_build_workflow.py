from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/korevaults-image-build.yml"


def test_workflow_is_build_only_and_pins_current_main() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    dispatch = workflow[True]["workflow_dispatch"]

    assert set(dispatch["inputs"]) == {
        "sourceSha",
        "confirmationPhrase",
        "correlationId",
    }
    assert set(workflow["permissions"]) == {"contents", "id-token"}

    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"' in text
    assert (
        "AUTHORIZED_DISPATCH_ACTOR: ${{ vars.KORENET_RUNBOOK_DISPATCH_ACTOR }}" in text
    )
    assert 'test "${DISPATCH_ACTOR}" = "${AUTHORIZED_DISPATCH_ACTOR}"' in text
    assert "from Scripts.pnr_preflight_check import check_pnr_preflight" in text
    assert (
        'BUILD_TAG="${SOURCE_SHA}-${CORRELATION_ID}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"'
        in text
    )
    assert '--image "mcp/korevaults:${BUILD_TAG}"' in text
    assert (
        "--file Tools/mcp-korevaults-server/Dockerfile "
        "Tools/mcp-korevaults-server" in text
    )
    assert "--file Dockerfile Tools/mcp-korevaults-server" not in text
    assert "korenetsacr.azurecr.io" in text
    assert '"deploymentPerformed": False' in text
    assert "az aks get-credentials" in text
    assert "AKS_RESOURCE_GROUP: korenetprod" in text
    assert "kubectl -n korenet port-forward service/koreops-pnr" in text
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in text
    assert "actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020" in text
    assert "azure/login@7184910d9eb2b1c5e48f7073824a90609bb9b6d6" in text
    assert text.index("azure/use-kubelogin@") < text.index(
        "kubelogin convert-kubeconfig"
    )
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in text


def test_workflow_emits_source_bound_immutable_digest_receipt() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert '"sourceSha": os.environ["SOURCE_SHA"]' in text
    assert '"workflowRunId": os.environ["GITHUB_RUN_ID"]' in text
    assert '"buildTag": os.environ["BUILD_TAG"]' in text
    assert '[[ "${MCP_DIGEST}" =~ ^sha256:[a-f0-9]{64}$ ]]' in text
    assert "contains(tags, '${BUILD_TAG}')" in text
    assert (
        "f\"{os.environ['REGISTRY']}/mcp/korevaults@{os.environ['MCP_DIGEST']}\""
        in text
    )
    assert "korevaults-image-build-receipt-${{ inputs.correlationId }}" in text

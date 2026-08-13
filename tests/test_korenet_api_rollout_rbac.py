from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Infrastructure" / "rbac" / "korenet-api-rollout-executor-rbac.yaml"
BOOTSTRAP_WORKFLOW = (
    ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"
)


def _documents() -> dict[str, dict]:
    documents = [
        document
        for document in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
        if document
    ]
    return {document["kind"]: document for document in documents}


def test_api_rollout_role_is_scoped_to_live_deployment() -> None:
    role = _documents()["Role"]

    assert role["metadata"]["namespace"] == "korenet"
    assert role["rules"] == [
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "verbs": ["get", "patch", "watch"],
            "resourceNames": ["korenet-akskoreneet-korenet-api"],
        },
        {
            "apiGroups": ["secrets-store.csi.x-k8s.io"],
            "resources": ["secretproviderclasses"],
            "verbs": ["get", "patch"],
            "resourceNames": [
                "korenet-akskoreneet-korenet-api-vector-zulu-credentials"
            ],
        },
    ]


def test_api_rollout_role_binding_uses_live_executor_identity() -> None:
    binding = _documents()["RoleBinding"]

    assert binding["metadata"]["namespace"] == "korenet"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"] == {
        "kind": "Role",
        "name": "korenet-api-rollout-executor",
        "apiGroup": "rbac.authorization.k8s.io",
    }


def test_executor_bootstrap_applies_and_verifies_api_rollout_role() -> None:
    workflow = BOOTSTRAP_WORKFLOW.read_text(encoding="utf-8")

    assert (
        "kubectl apply -f Infrastructure/rbac/korenet-api-rollout-executor-rbac.yaml"
        in workflow
    )
    for verb in ("get", "patch", "watch"):
        assert (
            f"kubectl auth can-i {verb} deployment/korenet-akskoreneet-korenet-api"
            in workflow
        )
    spc = (
        "secretproviderclasses.secrets-store.csi.x-k8s.io/"
        "korenet-akskoreneet-korenet-api-vector-zulu-credentials"
    )
    for verb in ("get", "patch"):
        assert f"kubectl auth can-i {verb} {spc}" in workflow
    assert (
        "kubectl auth can-i patch secretproviderclasses.secrets-store.csi.x-k8s.io/"
        "api-rollout-spc-scope-sentinel" in workflow
    )
    assert (
        "kubectl auth can-i patch deployment/api-rollout-rbac-scope-sentinel"
        in workflow
    )
    assert '-n korenet)" = "no"' in workflow

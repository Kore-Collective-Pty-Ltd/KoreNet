import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml"
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def installer():
    path = ROOT / "Scripts/rb_api_redis_read_rbac_apply_001.py"
    spec = importlib.util.spec_from_file_location("redis_rbac_installer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "state", ["missing", "existing", "conflicting", "partial", "denied", "pnr"]
)
def test_redis_installer_refuses_overwrite_and_verifies_readback(state):
    module = installer()
    documents = module.expected_documents()
    objects = (
        {}
        if state in ("missing", "partial", "pnr")
        else {
            document["kind"].lower(): json.loads(json.dumps(document))
            for document in documents
        }
    )
    if state == "conflicting":
        objects["role"]["rules"][0]["verbs"].append("patch")
    created = []
    calls = []

    def run(arguments, content=None):
        calls.append(arguments)
        if "get" in arguments:
            kind = arguments[arguments.index("get") + 1]
            return json.dumps(objects[kind]) if kind in objects else ""
        if "--as" in arguments:
            return json.dumps({"status": {"allowed": state != "denied"}})
        if arguments[0] == "apply":
            assert "--dry-run=server" in arguments
            return "validated"
        assert arguments[:3] == ["create", "-f", "-"]
        if state == "partial" and created:
            raise RuntimeError("synthetic failure")
        document = json.loads(content)
        objects[document["kind"].lower()] = document
        created.append(document["kind"])
        return "created"

    def preflight():
        if state == "pnr":
            raise ValueError("closed")

    if state in ("missing", "existing"):
        result = module.apply_grants(documents, run, preflight)
        assert result["status"] == "COMPLETED_LOCAL"  # truth-wave W19: local bookkeeping completion
        assert len(created) == (4 if state == "missing" else 0)
    else:
        with pytest.raises((RuntimeError, ValueError)):
            module.apply_grants(documents, run, preflight)
        assert len(created) == (1 if state == "partial" else 0)
    assert all(
        "delete" not in arguments and "patch" not in arguments for arguments in calls
    )


def test_installer_approves_only_committed_manifest_shape():
    module = installer()
    assert list(yaml.safe_load_all(MANIFEST.read_text())) == module.expected_documents()


def test_dedicated_workflow_changes_only_read_grants():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/api-redis-read-rbac-apply.yml").read_text()
    )
    steps = workflow["jobs"]["apply"]["steps"]
    text = "\n".join(step.get("run", "") for step in steps)
    assert "CONFIRM RUNBOOK EXECUTION: RB-API-REDIS-READ-RBAC-APPLY-001" in text
    assert 'test "$SOURCE_SHA" = "$GITHUB_SHA"' in text
    assert "--workflow-apply" in text
    assert "kubectl apply" not in text
    assert "set image" not in text and "rollout restart" not in text
    assert "RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE" not in text
    assert workflow["jobs"]["apply"]["env"]["PNR_PREFLIGHT_DISABLED"] == "false"
    assert any(step.get("uses") == "azure/login@v2" for step in steps)


def test_dispatcher_is_packaged_and_never_reports_accepted_as_complete():
    entrypoint = (ROOT / "Tools/runbook-executor/src/index.ts").read_text()
    branch = entrypoint.split(
        "} else if (runbookId === API_REDIS_READ_RBAC_RUNBOOK_ID) {"
    )[1].split("} else if")[0]
    assert "rb_api_redis_read_rbac_apply_001.py" in branch
    assert (
        "receipt.status !== 'ACCEPTED' || receipt.completionVerified !== false"
        in branch
    )
    assert "OFFLINE_VALIDATION_ONLY" in branch
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text()
    payload = (
        (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt")
        .read_text()
        .splitlines()
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for relative in (
        "Scripts/rb_api_redis_read_rbac_apply_001.py",
        "config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml",
        str(MANIFEST.relative_to(ROOT)).replace("\\", "/"),
    ):
        assert f"{relative}|{relative}" in payload


@pytest.mark.parametrize(
    "defect", ["none", "hash", "source", "execute", "intent", "extra", "correlation"]
)
def test_installer_requires_source_bound_exact_intent(defect):
    module = installer()
    parameters = {
        "sourceSha": "a" * 40,
        "manifestSha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "executionIntentObject": dict(module.INTENT),
        "execute": False,
    }
    correlation = "7971d873-d21f-4050-a293-14a12b88e3dd"
    if defect == "hash":
        parameters["manifestSha256"] = "b" * 64
    if defect == "source":
        parameters["sourceSha"] = "main"
    if defect == "execute":
        parameters["execute"] = "true"
    if defect == "intent":
        parameters["executionIntentObject"]["financialExecution"] = True
    if defect == "extra":
        parameters["namespace"] = "other"
    if defect == "correlation":
        correlation = "not-a-uuid"
    if defect == "none":
        assert (
            module.validate_request(parameters, correlation, ROOT)
            == module.expected_documents()
        )
    else:
        with pytest.raises(ValueError):
            module.validate_request(parameters, correlation, ROOT)


@pytest.mark.parametrize(
    "status",
    [{}, {"allowed": "true"}, {"allowed": True, "evaluationError": "unavailable"}],
)
def test_permission_review_requires_positive_boolean_without_errors(status):
    with pytest.raises(ValueError):
        installer().verify_permissions(lambda *_: json.dumps({"status": status}))


def test_redis_read_grants_are_exact_and_bound_to_executor():
    role, binding, cluster_role, cluster_binding = list(
        yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
    )
    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    assert role["rules"] == [
        {
            "apiGroups": [""],
            "resources": ["services/proxy"],
            "resourceNames": ["korenet-api:8080"],
            "verbs": ["get"],
        }
    ]
    assert cluster_role["kind"] == "ClusterRole"
    assert cluster_role["rules"] == [
        {
            "apiGroups": [""],
            "resources": ["namespaces"],
            "resourceNames": ["kube-system"],
            "verbs": ["get"],
        }
    ]
    for grant, attached in [(role, binding), (cluster_role, cluster_binding)]:
        assert attached["kind"] == grant["kind"] + "Binding"
        assert attached["subjects"] == [
            {
                "kind": "ServiceAccount",
                "name": "mcp-runbook-executor-sa",
                "namespace": "korenet-copilot",
            }
        ]
        assert attached["roleRef"] == {
            "apiGroup": "rbac.authorization.k8s.io",
            "kind": grant["kind"],
            "name": grant["metadata"]["name"],
        }
    assert binding["metadata"]["namespace"] == "default"
    assert "namespace" not in cluster_binding["metadata"]


def test_redis_grants_require_explicit_opt_in_after_confirmation_and_pnr():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True))
    selection = trigger["workflow_dispatch"]["inputs"]["installReviewedRedisReadGrants"]
    assert selection["type"] == "boolean"
    assert selection["default"] is False
    steps = workflow["jobs"]["rollout"]["steps"]
    grant_steps = [step for step in steps if MANIFEST.name in step.get("run", "")]
    assert len(grant_steps) == 1
    step = grant_steps[0]
    assert step["if"] == "${{ inputs.installReviewedRedisReadGrants == true }}"
    names = [item.get("name") for item in steps]
    assert names.index(
        "Validate immutable image and bootstrap confirmation"
    ) < steps.index(step)
    assert names.index("Verify PNR armed and kill-switch clear") < steps.index(step)
    commands = step["run"]
    assert commands.index("--dry-run=server") < commands.index("kubectl apply -f")
    assert "get namespace/kube-system" in commands
    assert "get service/korenet-api:8080 --subresource=proxy" in commands
    assert "RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE" not in commands

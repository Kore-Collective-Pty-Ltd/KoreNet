from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK = "RB-ARGO-RECONCILIATION-CONTROL-001"


def test_argo_runbook_has_handler_registration_dispatch_and_packaging():
    spec = yaml.safe_load((ROOT / "config/runbooks" / f"{RUNBOOK}.yaml").read_text())
    source = (ROOT / spec["implementation"]["source"]).read_text()
    registry = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text()
    payload_manifest = (
        (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt")
        .read_text()
        .splitlines()
    )
    stager = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text()
    assert "export async function dispatchArgoReconciliationRunbook" in source
    assert "runbookId: ARGO_RECONCILIATION_RUNBOOK_ID" in registry
    assert (
        "await dispatchArgoReconciliationRunbook(corrId, confirmationPhrase, runbookId, parameters)"
        in registry
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert (
        f"config/runbooks/{RUNBOOK}.yaml|config/runbooks/{RUNBOOK}.yaml"
        in payload_manifest
    )
    assert f'Copy-RepoPath "config/runbooks/{RUNBOOK}.yaml"' in stager
    registration = registry.split("runbookId: ARGO_RECONCILIATION_RUNBOOK_ID,", 1)[
        1
    ].split("\n  },", 1)[0]
    assert "eligibleOnlyAfterArming: true" in registration
    assert "executionIntentRequired: true" in registration
    assert "supervisedRestorationAcknowledged" in registration
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["maintenanceWindow"]["automaticResume"] is False
    dispatch = registry.split(
        "} else if (runbookId === ARGO_RECONCILIATION_RUNBOOK_ID)", 1
    )[1].split("} else if", 1)[0]
    assert "publishAuditEvent" in dispatch
    assert "korenet-infrastructure-errors" in dispatch


def test_argo_permissions_cannot_delete_or_patch_arbitrary_workloads():
    documents = list(
        yaml.safe_load_all(
            (
                ROOT
                / "deploy/k8s/mcp-runbook-executor/rbac-argo-reconciliation-control.yaml"
            ).read_text()
        )
    )
    role, binding = documents
    assert role["metadata"]["namespace"] == "argocd"
    writes = [rule for rule in role["rules"] if "patch" in rule["verbs"]]
    assert {name for rule in writes for name in rule["resourceNames"]} == {
        "argocd-application-controller",
        "argocd-applicationset-controller",
    }
    assert all(
        not set(rule["verbs"]) & {"delete", "create", "update", "*"}
        for rule in role["rules"]
    )
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    deployment = next(
        doc
        for doc in yaml.safe_load_all(
            (ROOT / "deploy/k8s/mcp-runbook-executor/deployment.yaml").read_text()
        )
        if isinstance(doc, dict) and doc.get("kind") == "Deployment"
    )
    assert (
        deployment["spec"]["template"]["spec"]["serviceAccountName"]
        == binding["subjects"][0]["name"]
    )
    assert all(
        rule["resources"] in [["deployments"], ["statefulsets"]] for rule in writes
    )
    assert all(rule["apiGroups"] == ["apps"] for rule in writes)

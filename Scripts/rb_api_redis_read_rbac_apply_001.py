# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Install only the approved Redis verification reads through a dedicated workflow."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import yaml

RUNBOOK_ID = "RB-API-REDIS-READ-RBAC-APPLY-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MANIFEST = "deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml"
WORKFLOW = "api-redis-read-rbac-apply.yml"
REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
SUBJECT = "system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa"
SUBJECTS = [{"kind": "ServiceAccount", "name": "mcp-runbook-executor-sa", "namespace": "korenet-copilot"}]
INTENT = {"runbookId": RUNBOOK_ID, "requestedAction": "INSTALL_APPROVED_REDIS_READ_GRANTS", "financialExecution": False}


def expected_documents() -> list[dict]:
    documents = []
    for kind, name, namespace, resource, resource_name in (
        ("Role", "api-redis-verification", "default", "services/proxy", "korenet-api:8080"),
        ("ClusterRole", "api-redis-cluster-identity", None, "namespaces", "kube-system"),
    ):
        metadata = {"name": name, **({"namespace": namespace} if namespace else {})}
        documents.append({"apiVersion": "rbac.authorization.k8s.io/v1", "kind": kind, "metadata": metadata,
                          "rules": [{"apiGroups": [""], "resources": [resource], "resourceNames": [resource_name], "verbs": ["get"]}]})
        documents.append({"apiVersion": "rbac.authorization.k8s.io/v1", "kind": kind + "Binding", "metadata": dict(metadata),
                          "subjects": SUBJECTS, "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": kind, "name": name}})
    return documents


def validate_request(parameters: dict, correlation_id: str, root: Path) -> list[dict]:
    UUID(correlation_id)
    if not isinstance(parameters, dict) or set(parameters) - {"sourceSha", "manifestSha256", "execute", "executionIntentObject"}:
        raise ValueError("Unsupported parameters")
    if not isinstance(parameters.get("sourceSha"), str) or not re.fullmatch(r"[a-f0-9]{40}", parameters["sourceSha"]):
        raise ValueError("Immutable source required")
    if type(parameters.get("execute", False)) is not bool or parameters.get("executionIntentObject") != INTENT:
        raise ValueError("Invalid execution intent")
    content = (root / MANIFEST).read_bytes()
    if hashlib.sha256(content).hexdigest() != parameters.get("manifestSha256"):
        raise ValueError("Manifest checksum mismatch")
    documents = list(yaml.safe_load_all(content))
    if documents != expected_documents():
        raise ValueError("Manifest differs from approved four-object scope")
    return documents


def kubectl(arguments: list[str], input_text: str | None = None) -> str:
    result = subprocess.run(["kubectl", "--context", "akskoreneet", "--request-timeout=20s", *arguments],
                            input=input_text, capture_output=True, text=True, timeout=60, check=False)
    if result.returncode:
        raise RuntimeError("Kubernetes operation failed; raw output withheld")
    return result.stdout


def target(document: dict) -> list[str]:
    namespace = document["metadata"].get("namespace")
    return (["-n", namespace] if namespace else []) + ["get", document["kind"].lower(), document["metadata"]["name"], "--ignore-not-found", "-o", "json"]


def verify_object(actual: dict, expected: dict) -> None:
    fields = ("rules",) if "rules" in expected else ("subjects", "roleRef")
    if actual.get("apiVersion") != expected["apiVersion"] or actual.get("kind") != expected["kind"]:
        raise ValueError("Unexpected RBAC kind")
    metadata = actual.get("metadata", {})
    if metadata.get("name") != expected["metadata"]["name"] or metadata.get("namespace") != expected["metadata"].get("namespace"):
        raise ValueError("Unexpected RBAC target")
    if metadata.get("deletionTimestamp") or actual.get("aggregationRule") is not None:
        raise ValueError("Managed or deleting RBAC refused")
    if any(actual.get(field) != expected[field] for field in fields):
        raise ValueError("Conflicting RBAC; overwrite refused")


def verify_permissions(run) -> dict:
    permissions = {}
    for label, attributes in (
        ("clusterIdentity", {"group": "", "resource": "namespaces", "name": "kube-system", "verb": "get"}),
        ("serviceProxy", {"group": "", "resource": "services", "subresource": "proxy", "namespace": "default", "name": "korenet-api:8080", "verb": "get"}),
    ):
        request = {"apiVersion": "authorization.k8s.io/v1", "kind": "SelfSubjectAccessReview", "spec": {"resourceAttributes": attributes}}
        response = json.loads(run(["create", "--validate=false", "--as", SUBJECT, "-f", "-", "-o", "json"], json.dumps(request)))
        status = response.get("status", {})
        if status.get("evaluationError") or status.get("allowed") is not True:
            raise ValueError("Required effective read permission unavailable")
        permissions[label] = True
    return permissions


def apply_grants(documents: list[dict], run=kubectl, preflight=None) -> dict:
    if documents != expected_documents() or preflight is None:
        raise ValueError("Exact scope and active preflight required")
    preflight()
    missing = []
    for document in documents:
        raw = run(target(document))
        if raw.strip():
            verify_object(json.loads(raw), document)
        else:
            missing.append(document)
    run(["apply", "--dry-run=server", "-f", "-", "-o", "name"], yaml.safe_dump_all(documents))
    created = []
    try:
        for document in missing:
            preflight()
            run(["create", "-f", "-", "-o", "name"], json.dumps(document))
            created.append(document["kind"] + "/" + document["metadata"]["name"])
        for document in documents:
            verify_object(json.loads(run(target(document))), document)
        permissions = verify_permissions(run)
    except Exception as error:
        raise RuntimeError("Grant result unverified; reconcile retained exact-scope objects before retrying") from error
    return {"status": "COMPLETED_LOCAL", "createdObjects": created, "permissions": permissions}


def dispatch(parameters: dict, correlation_id: str) -> dict:
    from rb_globalpipelines_image_build_001 import github_json, github_request, mint_installation_token, require_github_app_credentials, resolve_current_main

    token = mint_installation_token(*require_github_app_credentials())
    if resolve_current_main(token) != parameters["sourceSha"]:
        raise ValueError("Source must equal current main")
    response = github_json("GET", f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=100", token)
    runs = response.get("workflow_runs")
    if not isinstance(runs, list):
        raise ValueError("Invalid workflow listing")
    matches = [run for run in runs if run.get("display_title") == f"Redis verification RBAC {correlation_id}"]
    if any(run.get("head_sha") != parameters["sourceSha"] for run in matches):
        raise ValueError("Correlation reused for a different source")
    if not matches:
        github_request("POST", f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/dispatches", token,
                       {"ref": "main", "inputs": {"sourceSha": parameters["sourceSha"], "manifestSha256": parameters["manifestSha256"],
                                                  "confirmationPhrase": PHRASE, "correlationId": correlation_id}}, expected_statuses=(204,))
    return {"status": "ACCEPTED", "workflow": WORKFLOW, "completionVerified": False}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    event = {"eventType": "redis.read.rbac.result", "source": "redis-read-rbac", "runbookId": RUNBOOK_ID,
             "correlationId": correlation_id, "causationId": correlation_id, "timestampUtc": datetime.now(timezone.utc).isoformat(),
             "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c", "readsSecretContents": False, "activatesRedisRunbook": False}
    try:
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID or os.environ.get("KORENET_CONFIRMATION_PHRASE") != PHRASE:
            raise ValueError("Identity or confirmation mismatch")
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
        documents = validate_request(parameters, correlation_id, root)
        event.update(sourceSha=parameters["sourceSha"], manifestSha256=parameters["manifestSha256"])
        if sys.argv[1:] not in ([], ["--workflow-apply"]):
            raise ValueError("Unsupported execution mode")
        if not parameters.get("execute", False):
            event.update(status="COMPLETED_LOCAL", mode="OFFLINE_VALIDATION_ONLY")
        elif sys.argv[1:] == ["--workflow-apply"]:
            from pnr_preflight_check import check_pnr_preflight

            if os.environ.get("GITHUB_WORKFLOW_REF") != f"{REPOSITORY}/.github/workflows/{WORKFLOW}@refs/heads/main" or os.environ.get("GITHUB_SHA") != parameters["sourceSha"]:
                raise ValueError("Dedicated source-bound main workflow required")
            def preflight():
                if os.environ.get("PNR_PREFLIGHT_DISABLED") != "false" or not os.environ.get("PNR_PREFLIGHT_URL") or check_pnr_preflight().get("allowed") is not True:
                    raise ValueError("PNR preflight refused")
            event.update(apply_grants(documents, preflight=preflight))
        else:
            event.update(dispatch(parameters, correlation_id))
        event["severity"] = "LOW"
        code = 0
    except Exception as error:
        event.update(status="FAILED", severity="HIGH", errorType=type(error).__name__, message="Redis read grant failed; reconcile retained objects and correlated workflow evidence")
        code = 1
    print(json.dumps(event))
    if os.environ.get("RECEIPT_PATH"):
        Path(os.environ["RECEIPT_PATH"]).write_text(json.dumps(event, indent=2), encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
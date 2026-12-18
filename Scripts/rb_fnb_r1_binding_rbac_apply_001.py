# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Install the owner-approved named-Secret read grant via a separate OIDC workflow."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import yaml

RUNBOOK_ID = "RB-FNB-R1-BINDING-RBAC-APPLY-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MANIFEST = "deploy/k8s/mcp-runbook-executor/rbac-fnb-r1-binding-read.yaml"
NAME = "runbook-executor-fnb-r1-binding-read"
NAMESPACE = "korenet-copilot"
SECRET = "runbook-executor-fnb-r1"
SUBJECT = f"system:serviceaccount:{NAMESPACE}:mcp-runbook-executor-sa"
WORKFLOW = "fnb-r1-binding-rbac-apply.yml"
REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
RULES = [
    {
        "apiGroups": [""],
        "resources": ["secrets"],
        "resourceNames": [SECRET],
        "verbs": ["get"],
    }
]
SUBJECTS = [
    {
        "kind": "ServiceAccount",
        "name": "mcp-runbook-executor-sa",
        "namespace": NAMESPACE,
    }
]
ROLE_REF = {"apiGroup": "rbac.authorization.k8s.io", "kind": "Role", "name": NAME}


def validate_manifest(content: bytes) -> list[dict]:
    documents = list(yaml.safe_load_all(content))
    if len(documents) != 2:
        raise ValueError("Exactly one Role and RoleBinding are required")
    for document, kind in zip(documents, ("Role", "RoleBinding")):
        fields = {"rules"} if kind == "Role" else {"subjects", "roleRef"}
        if (
            not isinstance(document, dict)
            or document.get("apiVersion") != "rbac.authorization.k8s.io/v1"
            or document.get("kind") != kind
            or document.get("metadata", {}).get("name") != NAME
            or document.get("metadata", {}).get("namespace") != NAMESPACE
            or set(document) - {"apiVersion", "kind", "metadata"} - fields
            or set(document.get("metadata", {})) - {"name", "namespace", "labels"}
        ):
            raise ValueError("RBAC object differs from the approved scope")
    if documents[0].get("rules") != RULES:
        raise ValueError("Only the approved named-Secret get rule is allowed")
    if (
        documents[1].get("subjects") != SUBJECTS
        or documents[1].get("roleRef") != ROLE_REF
    ):
        raise ValueError("Unexpected binding subject or role reference")
    return documents


def validate_request(parameters: dict, correlation_id: str, root: Path) -> list[dict]:
    UUID(correlation_id)
    if not isinstance(parameters, dict) or set(parameters) - {
        "sourceSha",
        "manifestSha256",
        "execute",
        "executionIntentObject",
    }:
        raise ValueError("Unsupported request parameters")
    if not re.fullmatch(r"[a-f0-9]{40}", parameters.get("sourceSha", "")):
        raise ValueError("An immutable source commit is required")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    if parameters.get("executionIntentObject") != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "APPLY_FNB_R1_BINDING_READ_RBAC",
        "financialExecution": False,
    }:
        raise ValueError("Fixed-scope non-financial intent is required")
    content = (root / MANIFEST).read_bytes()
    if parameters.get("manifestSha256") != hashlib.sha256(content).hexdigest():
        raise ValueError("Reviewed manifest checksum mismatch")
    return validate_manifest(content)


def kubectl(arguments: list[str], input_text: str | None = None) -> str:
    result = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", NAMESPACE, *arguments],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("RBAC Kubernetes operation failed; raw output withheld")
    return result.stdout


def verify_object(actual: dict, expected: dict) -> None:
    if (
        actual.get("metadata", {}).get("name") != NAME
        or actual.get("metadata", {}).get("namespace") != NAMESPACE
    ):
        raise ValueError("RBAC readback target mismatch")
    for field in (
        ("rules",) if expected["kind"] == "Role" else ("subjects", "roleRef")
    ):
        if actual.get(field) != expected.get(field):
            raise ValueError("Conflicting RBAC; no overwrite permitted")


def verify_permissions(run) -> dict:
    checks = {
        "getBinding": ("get", SECRET, True),
        "getOtherSecret": ("get", "fnb-r1-scope-sentinel", False),
        "listSecrets": ("list", None, False),
        "createSecrets": ("create", None, False),
        "updateBinding": ("update", SECRET, False),
    }
    permissions = {}
    for key, (verb, name, expected) in checks.items():
        attributes = {
            "namespace": NAMESPACE,
            "verb": verb,
            "group": "",
            "resource": "secrets",
        }
        if name:
            attributes["name"] = name
        review = {
            "apiVersion": "authorization.k8s.io/v1",
            "kind": "SelfSubjectAccessReview",
            "spec": {"resourceAttributes": attributes},
        }
        response = json.loads(
            run(
                ["create", "--validate=false", "--as", SUBJECT, "-f", "-", "-o", "json"], json.dumps(review)
            )
        )
        status = response.get("status", {})
        if status.get("evaluationError") or type(status.get("allowed")) is not bool:
            raise ValueError("Permission evaluation unavailable")
        permissions[key] = status["allowed"]
        if permissions[key] != expected:
            raise ValueError(f"Effective permission boundary failed: {key}")
    return permissions


def apply_grant(root: Path, documents: list[dict], run=kubectl) -> dict:
    missing = []
    for document in documents:
        value = run(
            ["get", document["kind"].lower(), NAME, "--ignore-not-found", "-o", "json"]
        )
        if value.strip():
            verify_object(json.loads(value), document)
        else:
            missing.append(document)
    run(["apply", "--dry-run=server", "-f", str(root / MANIFEST), "-o", "name"])
    created = []
    try:
        with TemporaryDirectory(prefix="fnb-rbac-") as directory:
            for index, document in enumerate(missing):
                file = Path(directory) / f"resource-{index}.json"
                file.write_text(json.dumps(document), encoding="utf-8")
                run(["create", "-f", str(file), "-o", "name"])
                created.append(document["kind"])
        for document in documents:
            verify_object(
                json.loads(run(["get", document["kind"].lower(), NAME, "-o", "json"])),
                document,
            )
        permissions = verify_permissions(run)
    except Exception as error:
        raise RuntimeError(
            f"RBAC result unverified; reconcile retained objects: {','.join(created)}"
        ) from error
    return {
        "status": "COMPLETED_LOCAL",
        "createdObjects": created,
        "permissions": permissions,
    }


def dispatch(parameters: dict, correlation_id: str) -> dict:
    from rb_globalpipelines_image_build_001 import (
        github_json,
        github_request,
        mint_installation_token,
        require_github_app_credentials,
        resolve_current_main,
    )

    token = mint_installation_token(*require_github_app_credentials())
    if resolve_current_main(token) != parameters["sourceSha"]:
        raise ValueError("sourceSha must equal current main")
    title = f"FNB R1 binding RBAC {correlation_id}"
    response = github_json(
        "GET",
        f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=100",
        token,
    )
    runs = response.get("workflow_runs")
    if not isinstance(runs, list):
        raise ValueError("Malformed workflow listing")
    existing = [run for run in runs if run.get("display_title") == title]
    if any(run.get("head_sha") != parameters["sourceSha"] for run in existing):
        raise ValueError("Correlation already used for another source")
    if not existing:
        github_request(
            "POST",
            f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/dispatches",
            token,
            {
                "ref": "main",
                "inputs": {
                    "sourceSha": parameters["sourceSha"],
                    "manifestSha256": parameters["manifestSha256"],
                    "confirmationPhrase": PHRASE,
                    "correlationId": correlation_id,
                },
            },
            expected_statuses=(204,),
        )
    return {"status": "ACCEPTED", "workflow": WORKFLOW, "completionVerified": False}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    event = {
        "eventType": "fnb.r1.binding.rbac.result",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "fnb-r1-binding-rbac",
        "movesMoney": False,
        "readsSecretContents": False,
        "paymentSubmitted": False,
    }
    code = 0
    try:
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE") != PHRASE
        ):
            raise ValueError("Runbook identity or confirmation mismatch")
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
        documents = validate_request(parameters, correlation_id, root)
        event.update(
            sourceSha=parameters["sourceSha"],
            manifestSha256=parameters["manifestSha256"],
        )
        if not parameters.get("execute", False):
            event.update(status="COMPLETED_LOCAL", mode="DRY_RUN", grant=RULES)
        elif sys.argv[1:] == ["--workflow-apply"]:
            from pnr_preflight_check import check_pnr_preflight

            if (
                os.environ.get("GITHUB_WORKFLOW_REF")
                != f"{REPOSITORY}/.github/workflows/{WORKFLOW}@refs/heads/main"
            ):
                raise ValueError("Dedicated main-branch OIDC workflow required")
            if os.environ.get("GITHUB_SHA") != parameters["sourceSha"]:
                raise ValueError("Workflow commit differs from approved source")
            if os.environ.get(
                "PNR_PREFLIGHT_DISABLED"
            ) != "false" or not os.environ.get("PNR_PREFLIGHT_URL"):
                raise ValueError("Active PNR configuration required")
            if check_pnr_preflight().get("allowed") is not True:
                raise ValueError("PNR preflight refused")
            event.update(apply_grant(root, documents))
        elif not sys.argv[1:]:
            event.update(dispatch(parameters, correlation_id))
        else:
            raise ValueError("Unsupported execution mode")
        event["severity"] = "LOW"
    except Exception as error:
        event.update(
            status="FAILED",
            severity="HIGH",
            errorType=type(error).__name__,
            message="RBAC request failed; reconcile correlated workflow and retained exact-scope objects before retrying",
        )
        code = 1
    print(json.dumps(event))
    if os.environ.get("RECEIPT_PATH"):
        Path(os.environ["RECEIPT_PATH"]).write_text(
            json.dumps(event, indent=2), encoding="utf-8"
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())

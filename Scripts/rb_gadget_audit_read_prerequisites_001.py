# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Fixed-scope Gadget read grants through the independently authorized OIDC workflow."""

from __future__ import annotations

import base64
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
from generate_approval_envelope import canonicalize
from rb_api_redis_read_rbac_apply_001 import kubectl, target, verify_object

RUNBOOK_ID = "RB-GADGET-AUDIT-READ-PREREQUISITES-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MANIFEST = "deploy/k8s/mcp-runbook-executor/rbac-gadget-audit-read.yaml"
WORKFLOW = "gadget-audit-read-prerequisites.yml"
REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
SUBJECT = "system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa"
PROPOSAL_CORRELATION = "303076bf-76e4-4d89-a6c8-3101fc3910d9"
EXECUTOR_APP_ID = "3909795"
INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "GRANT_TWO_NAMED_GADGET_AUDIT_READ_PREREQUISITES",
    "changesExecutorPrivileges": True,
    "grantsWritePrivileges": False,
    "movesMoney": False,
    "setsCustomerVisible": False,
}
TARGETS = (
    (
        "default",
        "mcp-runbook-executor-gadget-projection-read",
        "secrets-store.csi.x-k8s.io",
        "secretproviderclasses",
        "korenet-prime-runtime-keyvault",
    ),
    (
        "korenet-copilot",
        "mcp-runbook-executor-gadget-authority-read",
        "",
        "secrets",
        "korenet-trusted-authorities",
    ),
)


def expected_documents():
    result = []
    for namespace, name, group, resource, resource_name in TARGETS:
        metadata = {
            "name": name,
            "namespace": namespace,
            "labels": {
                "app.kubernetes.io/name": "mcp-runbook-executor",
                "app.kubernetes.io/part-of": "korenet-mcp",
            },
            "annotations": {
                "korenet.cloud/proposal-correlation-id": PROPOSAL_CORRELATION
            },
        }
        result.extend(
            [
                {
                    "apiVersion": "rbac.authorization.k8s.io/v1",
                    "kind": "Role",
                    "metadata": metadata,
                    "rules": [
                        {
                            "apiGroups": [group],
                            "resources": [resource],
                            "resourceNames": [resource_name],
                            "verbs": ["get"],
                        }
                    ],
                },
                {
                    "apiVersion": "rbac.authorization.k8s.io/v1",
                    "kind": "RoleBinding",
                    "metadata": dict(metadata),
                    "subjects": [
                        {
                            "kind": "ServiceAccount",
                            "name": "mcp-runbook-executor-sa",
                            "namespace": "korenet-copilot",
                        }
                    ],
                    "roleRef": {
                        "apiGroup": "rbac.authorization.k8s.io",
                        "kind": "Role",
                        "name": name,
                    },
                },
            ]
        )
    return result


def validate_request(parameters, correlation_id, root):
    UUID(correlation_id)
    required = {
        "sourceSha",
        "manifestSha256",
        "expectedRegistryUid",
        "expectedRegistryResourceVersion",
        "executionIntentObject",
    }
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise ValueError("Required Gadget grant parameters missing")
    if parameters.keys() - (required | {"execute"}):
        raise ValueError("Unsupported Gadget grant parameters")
    if (
        not isinstance(parameters["sourceSha"], str)
        or not re.fullmatch(r"[a-f0-9]{40}", parameters["sourceSha"])
        or not isinstance(parameters["manifestSha256"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", parameters["manifestSha256"])
        or type(parameters.get("execute", False)) is not bool
        or canonicalize(parameters["executionIntentObject"]) != canonicalize(INTENT)
    ):
        raise ValueError("Invalid source, hash, execute flag or fixed grant intent")
    UUID(parameters["expectedRegistryUid"])
    if not re.fullmatch(r"[0-9]+", parameters["expectedRegistryResourceVersion"]):
        raise ValueError("Registry resource version required")
    raw = (root / MANIFEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != parameters["manifestSha256"]:
        raise ValueError("Reviewed manifest bytes changed")
    documents = list(yaml.safe_load_all(raw))
    if documents != expected_documents():
        raise ValueError("Manifest differs from the two approved named GET grants")
    return documents


def verify_approval(parameters, correlation_id, envelope, run=kubectl, now=None):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    fields = {
        "version",
        "algorithm",
        "authorityId",
        "authorityRole",
        "sourceChannel",
        "runbookId",
        "correlationId",
        "parametersSha256",
        "nonce",
        "issuedAt",
        "expiresAt",
        "signature",
    }
    if not isinstance(envelope, dict) or set(envelope) != fields:
        raise ValueError("Complete original RS256 envelope required")
    if (
        type(envelope["version"]) is not int
        or envelope["version"] != 1
        or envelope["algorithm"] != "RS256"
        or envelope["runbookId"] != RUNBOOK_ID
        or envelope["correlationId"] != correlation_id
        or envelope["parametersSha256"]
        != hashlib.sha256(canonicalize(parameters).encode()).hexdigest()
        or not isinstance(envelope["nonce"], str)
        or not 16 <= len(envelope["nonce"]) <= 128
    ):
        raise ValueError("Approval is not bound to this exact grant request")
    issued = datetime.fromisoformat(envelope["issuedAt"].replace("Z", "+00:00"))
    expires = datetime.fromisoformat(envelope["expiresAt"].replace("Z", "+00:00"))
    current = now or datetime.now(timezone.utc)
    if (
        not issued <= current < expires
        or not 0 < (expires - issued).total_seconds() <= 300
    ):
        raise ValueError("Approval expired, not yet valid or exceeds short lifetime")
    registry = json.loads(
        run(
            [
                "-n",
                "korenet-copilot",
                "get",
                "secret",
                "korenet-trusted-authorities",
                "-o",
                "json",
            ]
        )
    )
    metadata = registry.get("metadata", {})
    data = registry.get("data", {})
    if (
        metadata.get("uid") != parameters["expectedRegistryUid"]
        or metadata.get("resourceVersion")
        != parameters["expectedRegistryResourceVersion"]
        or set(data) != {"registry-json"}
        or registry.get("stringData")
    ):
        raise ValueError("Reviewed public registry baseline or field set changed")
    raw = base64.b64decode(data["registry-json"], validate=True)
    if b"PRIVATE KEY" in raw:
        raise ValueError("Non-public key material in registry; grant refused")
    authorities = json.loads(raw)
    if not isinstance(authorities, list) or any(
        not isinstance(item, dict)
        or set(item)
        - {
            "authorityId",
            "roles",
            "sourceChannels",
            "algorithms",
            "enabled",
            "publicKeyPem",
            "automated",
            "keyRef",
            "note",
        }
        for item in authorities
    ):
        raise ValueError("Unreviewed authority registry content; grant refused")
    matches = [
        a for a in authorities if a.get("authorityId") == envelope["authorityId"]
    ]
    if len(matches) != 1:
        raise ValueError("Approval authority missing or ambiguous")
    authority = matches[0]
    if (
        authority.get("enabled") is not True
        or envelope["authorityRole"] not in authority.get("roles", [])
        or envelope["sourceChannel"] not in authority.get("sourceChannels", [])
        or "RS256" not in authority.get("algorithms", [])
    ):
        raise ValueError("Approval authority revoked or not permitted")
    key = serialization.load_pem_public_key(authority["publicKeyPem"].encode())
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
        raise ValueError("Approved RSA public key required")
    unsigned = {k: v for k, v in envelope.items() if k != "signature"}
    key.verify(
        base64.b64decode(envelope["signature"], validate=True),
        canonicalize(unsigned).encode(),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )


def verify_grant_object(actual, expected):
    verify_object(actual, expected)
    metadata = actual["metadata"]
    labels = metadata.get("labels", {})
    annotations = metadata.get("annotations", {})
    if (
        metadata.get("ownerReferences")
        or labels.get("argocd.argoproj.io/instance")
        or annotations.get("argocd.argoproj.io/tracking-id")
        or labels.get("app.kubernetes.io/managed-by") == "Helm"
        or annotations.get("meta.helm.sh/release-name")
        or any(labels.get(k) != v for k, v in expected["metadata"]["labels"].items())
        or any(
            annotations.get(k) != v
            for k, v in expected["metadata"]["annotations"].items()
        )
    ):
        raise ValueError("Unexpected grant ownership or reviewed metadata")


def apply_grants(documents, preflight, run=kubectl, requested=None, *, checkpoint):
    if (
        documents != expected_documents()
        or not callable(preflight)
        or not callable(checkpoint)
    ):
        raise ValueError("Exact documents and active approval preflight required")
    requested = requested if requested is not None else []
    preflight()
    for document in documents:
        if run(target(document)).strip():
            raise ValueError("Existing grant object; reconcile instead of overwriting")
    for document in documents:
        preflight()
        preview = json.loads(
            run(
                ["create", "--dry-run=server", "-f", "-", "-o", "json"],
                json.dumps(document),
            )
        )
        verify_grant_object(preview, document)
    for document in documents:
        record = {
            "kind": document["kind"],
            "namespace": document["metadata"]["namespace"],
            "name": document["metadata"]["name"],
            "verified": False,
        }
        requested.append(record)
        checkpoint(requested)
        preflight()
        response = json.loads(
            run(["create", "-f", "-", "-o", "json"], json.dumps(document))
        )
        verify_grant_object(response, document)
        UUID(response["metadata"]["uid"])
        record["uid"] = response["metadata"]["uid"]
        record["verified"] = True
        checkpoint(requested)
    for document, record in zip(documents, requested):
        actual = json.loads(run(target(document)))
        verify_grant_object(actual, document)
        if actual["metadata"]["uid"] != record["uid"]:
            raise ValueError("Created grant was replaced; result unverified")
    for namespace, _, group, resource, name in TARGETS:
        review = {
            "apiVersion": "authorization.k8s.io/v1",
            "kind": "SubjectAccessReview",
            "spec": {
                "user": SUBJECT,
                "resourceAttributes": {
                    "namespace": namespace,
                    "group": group,
                    "resource": resource,
                    "name": name,
                    "verb": "get",
                },
            },
        }
        status = json.loads(
            run(["create", "-f", "-", "-o", "json"], json.dumps(review))
        )["status"]
        if status.get("evaluationError") or status.get("allowed") is not True:
            raise ValueError("Named read authorization not verified")
    return {
        "status": "COMPLETED_LOCAL",
        "createdObjects": requested,
        "namedReadsVerified": True,
    }


def dispatch(parameters, correlation_id, envelope):
    from rb_globalpipelines_image_build_001 import (
        github_json,
        github_request,
        mint_installation_token,
        require_github_app_credentials,
        resolve_current_main,
    )

    credentials = require_github_app_credentials()
    if credentials[0] != EXECUTOR_APP_ID:
        raise ValueError("Existing executor GitHub App identity required")
    token = mint_installation_token(*credentials)
    if resolve_current_main(token) != parameters["sourceSha"]:
        raise ValueError("Reviewed source must equal current main")
    response = github_json(
        "GET",
        f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=100",
        token,
    )
    runs = response.get("workflow_runs")
    if (
        not isinstance(runs, list)
        or len(runs) >= 100
        or type(response.get("total_count")) is not int
        or response["total_count"] != len(runs)
    ):
        raise ValueError("Workflow history unavailable; dispatch refused")
    correlation_prefix = f"Gadget audit read grants {correlation_id} / "
    nonce_suffix = " / " + envelope["nonce"]
    if any(
        r.get("display_title", "").startswith(correlation_prefix)
        or r.get("display_title", "").endswith(nonce_suffix)
        for r in runs
    ):
        raise ValueError(
            "Correlation or nonce already dispatched; reconcile existing workflow"
        )
    github_request(
        "POST",
        f"/repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/dispatches",
        token,
        {
            "ref": "main",
            "inputs": {
                "parametersJson": canonicalize(parameters),
                "approvalEnvelopeJson": canonicalize(envelope),
                "confirmationPhrase": PHRASE,
                "correlationId": correlation_id,
            },
        },
        expected_statuses=(204,),
    )
    return {"status": "ACCEPTED", "workflow": WORKFLOW, "completionVerified": False}


def require_workflow_context(parameters):
    expected = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/.github/workflows/{WORKFLOW}@refs/heads/main",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_SHA": parameters["sourceSha"],
    }
    if any(
        os.environ.get(key) != value for key, value in expected.items()
    ) or not os.environ.get("RECEIPT_PATH"):
        raise ValueError("Independent reviewed OIDC workflow context required")


def save_receipt(event):
    receipt = os.environ.get("RECEIPT_PATH")
    if receipt:
        path = Path(receipt)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(event, indent=2), encoding="utf-8")
        os.replace(temporary, path)


def main():
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    requested = []
    event = {
        "eventType": "gadget.audit.read-prerequisites.result",
        "source": RUNBOOK_ID,
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "severity": "HIGH",
        "backendRetryExecuted": False,
        "gadgetIngressChanged": False,
    }
    try:
        if sys.argv[1:] not in ([], ["--workflow-apply"]):
            raise ValueError("Unsupported grant invocation arguments")
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE") != PHRASE
        ):
            raise ValueError(
                "Exact runbook identity and operator confirmation required"
            )
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        documents = validate_request(
            parameters, correlation_id, Path(os.environ.get("REPO_ROOT", "."))
        )
        envelope = json.loads(os.environ.get("KORENET_APPROVAL_ENVELOPE_JSON", "{}"))
        if not parameters.get("execute", False):
            event.update(status="DRY_RUN_VALIDATED", executed=False)
        elif "--workflow-apply" in sys.argv:
            from pnr_preflight_check import check_pnr_preflight

            require_workflow_context(parameters)

            def preflight():
                verify_approval(parameters, correlation_id, envelope)
                if (
                    os.environ.get("PNR_PREFLIGHT_DISABLED") == "true"
                    or check_pnr_preflight().get("allowed") is not True
                ):
                    raise ValueError("PNR preflight refused grant mutation")

            def checkpoint(records):
                save_receipt(
                    {
                        **event,
                        "status": "UNKNOWN_RECONCILIATION_REQUIRED",
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "retainedOrRequestedObjects": records,
                        "retryAllowed": False,
                    }
                )

            event.update(
                apply_grants(
                    documents, preflight, requested=requested, checkpoint=checkpoint
                )
            )
        else:
            if (
                os.environ.get("RUNBOOK_ENABLE_GADGET_AUDIT_READ_PREREQUISITES")
                != "true"
            ):
                raise ValueError("Gadget grant dispatcher disabled")
            if not envelope:
                raise ValueError("Original verified approval envelope not forwarded")
            context = os.environ.get("KORENET_KUBE_CONTEXT", "")
            if context not in ("", "akskoreneet", "akskoreneet-admin"):
                raise ValueError("Executor context outside production")
            prefix = ["kubectl", "--context", context] if context else ["kubectl"]
            identity = subprocess.run(
                [*prefix, "auth", "whoami", "-o", "json"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if identity.returncode:
                raise ValueError(
                    "Actual executor Kubernetes identity could not be verified; raw output withheld"
                )
            if (
                json.loads(identity.stdout)
                .get("status", {})
                .get("userInfo", {})
                .get("username")
                != SUBJECT
            ):
                raise ValueError(
                    "Actual executor Kubernetes identity is not the grant subject"
                )
            event.update(dispatch(parameters, correlation_id, envelope))
    except Exception as error:
        event.update(
            status="UNKNOWN_RECONCILIATION_REQUIRED" if requested else "FAILED",
            reasonType=type(error).__name__,
            reason=(
                str(error)
                if isinstance(error, ValueError)
                else "Gadget read grant failed; reconcile retained request records"
            ),
            retainedOrRequestedObjects=requested,
            retryAllowed=False,
        )
    event["timestampUtc"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(event), flush=True)
    save_receipt(event)
    return 0 if event["status"] in ("COMPLETED", "COMPLETED_LOCAL", "ACCEPTED", "DRY_RUN_VALIDATED") else 1


if __name__ == "__main__":
    raise SystemExit(main())

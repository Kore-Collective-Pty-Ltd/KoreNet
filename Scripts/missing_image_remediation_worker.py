#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Apply a hash-bound, fail-closed multicluster image remediation contract."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-MISSING-IMAGE-REMEDIATION-001"
APPROVED_TEMPLATE_PATCHES = {
    ("treasury", "treasury"): "config/releases/treasury-regional-pod-template.v1.json",
    (
        "korenet-akskoreneet-teams-approval-integration",
        "teams-approval-integration",
    ): "config/releases/teams-approval-pod-template.v1.json",
}
ALLOWED_CLUSTERS = {
    "akskoreneet",
    "akskoreneet-australiaeast",
    "akskoreneet-canadacentral",
    "akskoreneet-eastus2",
}
DNS_NAME = re.compile(r"^[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?$")
IMAGE = re.compile(r"^korenetsacr\.azurecr\.io/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


class RemediationError(RuntimeError):
    pass


def canonical_json_sha256(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def run(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def command(args: list[str], timeout: int = 180) -> str:
    result = run(args, timeout)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "command failed").strip()[-2000:]
        raise RemediationError(f"{' '.join(args[:6])}: {detail}")
    return result.stdout


def load_contract(path: Path) -> dict[str, Any]:
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RemediationError("contract is unreadable or malformed") from error
    if not isinstance(contract, dict):
        raise RemediationError("contract must be an object")
    targets = contract.get("targets")
    if (
        contract.get("schemaVersion") != "1.0"
        or contract.get("runbookId") != RUNBOOK_ID
        or contract.get("resourceGroup") != "korenetprod"
        or contract.get("registry") != "korenetsacr.azurecr.io"
        or not isinstance(targets, list)
        or len(targets) != 19
    ):
        raise RemediationError("contract identity or target count is invalid")
    seen: set[tuple[str, str, str, str]] = set()
    for target in targets:
        if not isinstance(target, dict):
            raise RemediationError("target must be an object")
        cluster = target.get("cluster")
        fields = [target.get(key) for key in ("namespace", "workload", "container")]
        if cluster not in ALLOWED_CLUSTERS or not all(
            isinstance(value, str) and DNS_NAME.fullmatch(value) for value in fields
        ):
            raise RemediationError(
                "target has an unapproved cluster or Kubernetes name"
            )
        current = target.get("currentImage")
        desired = target.get("targetImage")
        service_account = target.get("serviceAccountName")
        if (
            not isinstance(current, str)
            or not current.startswith("korenetsacr.azurecr.io/")
            or not isinstance(desired, str)
            or not IMAGE.fullmatch(desired)
            or current == desired
            or (
                service_account is not None
                and (
                    not isinstance(service_account, str)
                    or not DNS_NAME.fullmatch(service_account)
                )
            )
        ):
            raise RemediationError("target image contract is invalid")
        patch_path = target.get("podTemplatePatch")
        patch_sha256 = target.get("podTemplatePatchSha256")
        if patch_path is not None or patch_sha256 is not None:
            if (
                patch_path
                != APPROVED_TEMPLATE_PATCHES.get(
                    (target.get("workload"), target.get("container"))
                )
                or not isinstance(patch_sha256, str)
                or not SHA256.fullmatch(patch_sha256)
            ):
                raise RemediationError("target pod-template patch contract is invalid")
        key = (cluster, *fields)
        if key in seen:
            raise RemediationError("contract contains a duplicate target")
        seen.add(key)
    return contract


def load_pod_template_patches(
    contract: dict[str, Any], contract_path: Path
) -> dict[str, Any]:
    repository_root = contract_path.resolve().parents[2]
    hydrated = copy.deepcopy(contract)
    for target in hydrated["targets"]:
        relative_path = target.get("podTemplatePatch")
        if relative_path is None:
            continue
        patch_path = repository_root / relative_path
        try:
            patch_bytes = patch_path.read_bytes()
            pod_template = json.loads(patch_bytes)
        except (OSError, json.JSONDecodeError) as error:
            raise RemediationError(
                "pod-template patch is unreadable or malformed"
            ) from error
        if canonical_json_sha256(pod_template) != target["podTemplatePatchSha256"]:
            raise RemediationError("pod-template patch SHA-256 mismatch")
        containers = pod_template.get("spec", {}).get("containers", [])
        matches = [
            item
            for item in containers
            if item.get("name") == target["container"]
            and item.get("image") == target["targetImage"]
        ]
        if len(matches) != 1 or not isinstance(pod_template.get("metadata"), dict):
            raise RemediationError("pod-template patch does not bind the target image")
        service_account = target.get("serviceAccountName")
        if (
            service_account is not None
            and pod_template.get("spec", {}).get("serviceAccountName")
            != service_account
        ):
            raise RemediationError(
                "pod-template patch does not bind the approved service account"
            )
        target["approvedPodTemplate"] = pod_template
    return hydrated


def kubectl(target: dict[str, Any], args: list[str], timeout: int = 180) -> str:
    return command(
        [
            "kubectl",
            "--context",
            target["cluster"],
            "-n",
            target["namespace"],
            *args,
        ],
        timeout,
    )


def deployment(target: dict[str, Any]) -> dict[str, Any]:
    try:
        return json.loads(
            kubectl(target, ["get", "deployment", target["workload"], "-o", "json"])
        )
    except json.JSONDecodeError as error:
        raise RemediationError("deployment query returned malformed JSON") from error


def deployment_image(body: dict[str, Any], container_name: str) -> str:
    containers = (
        body.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    )
    matches = [
        item.get("image") for item in containers if item.get("name") == container_name
    ]
    if len(matches) != 1 or not isinstance(matches[0], str):
        raise RemediationError(f"container {container_name} is missing or ambiguous")
    return matches[0]


def service_account_exists(target: dict[str, Any]) -> bool:
    service_account = target.get("serviceAccountName")
    if service_account is None:
        return True
    result = run(
        [
            "kubectl",
            "--context",
            target["cluster"],
            "-n",
            target["namespace"],
            "get",
            "serviceaccount",
            service_account,
            "-o",
            "name",
        ]
    )
    if result.returncode == 0:
        return True
    if "NotFound" in result.stderr or "not found" in result.stderr:
        return False
    detail = (result.stderr or result.stdout or "service account query failed").strip()
    raise RemediationError(detail[-2000:])


def create_service_account(target: dict[str, Any]) -> None:
    service_account = target["serviceAccountName"]
    kubectl(target, ["create", "serviceaccount", service_account])
    try:
        kubectl(
            target,
            [
                "label",
                "serviceaccount",
                service_account,
                "app.kubernetes.io/managed-by=korenet-remediation",
                f"korenet.cloud/runbook-id={RUNBOOK_ID}",
            ],
        )
    except Exception:
        delete_service_account(target)
        raise


def delete_service_account(target: dict[str, Any]) -> None:
    kubectl(
        target,
        [
            "delete",
            "serviceaccount",
            target["serviceAccountName"],
            "--ignore-not-found=true",
        ],
    )


def require_ready(target: dict[str, Any]) -> None:
    body = deployment(target)
    if deployment_image(body, target["container"]) != target["targetImage"]:
        raise RemediationError("deployment did not retain the approved target digest")
    desired = int(body.get("spec", {}).get("replicas", 1))
    status = body.get("status", {})
    if desired < 1 or int(status.get("availableReplicas", 0)) < desired:
        raise RemediationError(
            "deployment does not have all desired replicas available"
        )
    if int(status.get("observedGeneration", 0)) < int(
        body.get("metadata", {}).get("generation", 0)
    ):
        raise RemediationError(
            "deployment controller has not observed the approved generation"
        )


def preflight(contract: dict[str, Any]) -> list[dict[str, Any]]:
    plan: list[dict[str, Any]] = []
    for target in contract["targets"]:
        allowed = kubectl(
            target,
            ["auth", "can-i", "patch", f"deployment/{target['workload']}"],
        ).strip()
        if allowed != "yes":
            raise RemediationError(
                "workflow identity is not allowed to patch an approved deployment"
            )
        body = deployment(target)
        current = deployment_image(body, target["container"])
        if current not in (target["currentImage"], target["targetImage"]):
            raise RemediationError(
                f"current image drift for {target['cluster']}/{target['namespace']}/{target['workload']}"
            )
        if int(body.get("spec", {}).get("replicas", 1)) < 1:
            raise RemediationError("approved live deployment is now scaled to zero")
        service_account = target.get("serviceAccountName")
        live_service_account = (
            body.get("spec", {})
            .get("template", {})
            .get("spec", {})
            .get("serviceAccountName", "default")
        )
        if service_account is not None and live_service_account != service_account:
            raise RemediationError(
                f"service account drift for {target['cluster']}/{target['namespace']}/{target['workload']}"
            )
        service_account_missing = not service_account_exists(target)
        if service_account_missing:
            allowed = kubectl(target, ["auth", "can-i", "create", "serviceaccounts"])
            if allowed.strip() != "yes":
                raise RemediationError(
                    "workflow identity is not allowed to create an approved service account"
                )
        plan.append(
            {
                **target,
                "observedImage": current,
                "originalPodTemplate": copy.deepcopy(body["spec"]["template"]),
                "serviceAccountMissing": service_account_missing,
            }
        )
    return plan


def patch_image(target: dict[str, Any], image: str) -> None:
    kubectl(
        target,
        [
            "set",
            "image",
            f"deployment/{target['workload']}",
            f"{target['container']}={image}",
        ],
    )


def patch_pod_template(target: dict[str, Any], pod_template: dict[str, Any]) -> None:
    kubectl(
        target,
        [
            "patch",
            f"deployment/{target['workload']}",
            "--type=json",
            "-p",
            json.dumps(
                [
                    {
                        "op": "replace",
                        "path": "/spec/template",
                        "value": pod_template,
                    }
                ],
                separators=(",", ":"),
            ),
        ],
    )


def wait_for_rollout(target: dict[str, Any]) -> None:
    kubectl(
        target,
        ["rollout", "status", f"deployment/{target['workload']}", "--timeout=90s"],
        120,
    )


def apply(contract: dict[str, Any]) -> dict[str, Any]:
    plan = preflight(contract)
    changed: list[dict[str, Any]] = []
    created_service_accounts: list[dict[str, Any]] = []
    try:
        for target in plan:
            if target["observedImage"] == target["targetImage"]:
                try:
                    require_ready(target)
                    continue
                except RemediationError:
                    if target.get("approvedPodTemplate") is None:
                        raise
            current = deployment_image(deployment(target), target["container"])
            if current not in (target["currentImage"], target["targetImage"]):
                raise RemediationError(
                    f"current image changed after preflight for {target['cluster']}/{target['namespace']}/{target['workload']}"
                )
            changed.append(target)
            if target.get("serviceAccountMissing"):
                create_service_account(target)
                created_service_accounts.append(target)
            approved_template = target.get("approvedPodTemplate")
            if approved_template is not None:
                patch_pod_template(target, approved_template)
            else:
                patch_image(target, target["targetImage"])
            wait_for_rollout(target)
            require_ready(target)
    except Exception as error:
        rollback_errors: list[str] = []
        for target in reversed(changed):
            try:
                patch_pod_template(target, target["originalPodTemplate"])
                wait_for_rollout(target)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(
                    f"{target['cluster']}/{target['namespace']}/{target['workload']}: {rollback_error}"
                )
        for target in reversed(created_service_accounts):
            try:
                delete_service_account(target)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(
                    f"{target['cluster']}/{target['namespace']}/{target['serviceAccountName']}: {rollback_error}"
                )
        detail = f"rollout failed: {error}; rollbackErrors={rollback_errors}"
        raise RemediationError(detail) from error
    return {
        "status": "NOT_EVIDENCED",
        "targetCount": len(plan),
        "changedCount": len(changed),
        "alreadyCurrentCount": len(plan) - len(changed),
        "rolledBack": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--source-sha")
    parser.add_argument("--contract-sha256", required=True)
    parser.add_argument("--correlation-id")
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[a-f0-9]{64}", args.contract_sha256):
            raise RemediationError("contract SHA-256 is malformed")
        if (
            hashlib.sha256(args.contract.read_bytes()).hexdigest()
            != args.contract_sha256
        ):
            raise RemediationError("contract SHA-256 mismatch")
        contract = load_pod_template_patches(
            load_contract(args.contract), args.contract
        )
        if args.validate_only:
            print(
                json.dumps({"status": "VALID", "targetCount": len(contract["targets"])})
            )
            return 0
        if not all((args.receipt, args.source_sha, args.correlation_id)):
            raise RemediationError("execution receipt arguments are required")
        outcome = apply(contract)
        receipt = {
            "eventType": "missing_image.remediation.completed",
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "runbookId": RUNBOOK_ID,
            "correlationId": args.correlation_id,
            "causationId": args.correlation_id,
            "sourceSha": args.source_sha,
            "contractSha256": args.contract_sha256,
            "movesMoney": False,
            "setsCustomerVisible": True,
            **outcome,
        }
        assert args.receipt is not None
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt))
        return 0
    except RemediationError as error:
        print(json.dumps({"status": "FAILED", "reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

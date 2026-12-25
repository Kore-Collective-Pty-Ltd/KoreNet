#!/usr/bin/env python3
"""RB-FLEET-LIFE-WAVE2-ROLLOUT-001: scoped, rollback-capable LIFE wave-2 rollout."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-FLEET-LIFE-WAVE2-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "DEPLOY_FLEET_LIFE_WAVE2"
ROLLOUT_TIMEOUT_SECONDS = 300
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")

UNITS: dict[str, dict[str, Any]] = {
    "livinci-orchestrator": {
        "namespace": "default",
        "deployment": "livinci-orchestrator",
        "container": "livinci-orchestrator",
        "manifest": "deploy/k8s/livinci-orchestrator.yaml",
        "imageRepository": "korenetsacr.azurecr.io/livinci-orchestrator",
        "imageDigest": "sha256:6809c6e357542f13842bbf2def990f9439636b61a3f5f9a08dd639182ee29b3c",
        "agentKey": "livinci-codex",
        "agentId": "6d201236-5ab5-4ac1-b36c-8f902fbdfe3d",
        "requiredEnv": {
            "FLEET_AGENT_KEY",
            "FLEET_AGENT_ID",
            "FLEET_AGENT_DISPLAY_NAME",
            "FLEET_API_BASE_URL",
            "SERVICE_BUS_NAMESPACE_FQDN",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "KORE_LICK_HMAC_KEY",
        },
    },
    "qsm-relay": {
        "namespace": "korenet",
        "deployment": "qsm-relay",
        "container": "qsm-relay",
        "manifest": "deploy/k8s/qsm-relay.yaml",
        "imageRepository": "korenetsacr.azurecr.io/qsm-relay",
        "imageDigest": "sha256:1178eec8d8ceefbf7bb1b9dfb908bc4d69de7f75038e0e6d149eb743d4dbe9bb",
        "agentKey": "quantum-satellite-mesh",
        "agentId": "ed9e6eda-e675-4a43-aedb-88c094d2c25b",
        "requiredEnv": {
            "FLEET_AGENT_KEY",
            "FLEET_AGENT_ID",
            "FLEET_AGENT_DISPLAY_NAME",
            "FLEET_API_BASE_URL",
            "SERVICE_BUS_NAMESPACE_FQDN",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "KORE_LICK_HMAC_KEY",
        },
    },
    "teams-inbound-responder": {
        "namespace": "korenet-copilot",
        "deployment": "teams-inbound-responder",
        "container": "teams-inbound-responder",
        "manifest": "services/teams-inbound-responder/k8s/deployment.yaml",
        "imageRepository": "korenetsacr.azurecr.io/korenet/teams-inbound-responder",
        "imageDigest": "sha256:949380ab6560d617bb382ec615eda31b5425f0c6a6f24adbd78ceb677b4f11ba",
        "agentKey": "graph-agent",
        "agentId": "ec240c51-f030-4c33-8691-55d7a9dffb0b",
        "requiredEnv": {
            "FLEET_AGENT_KEY",
            "FLEET_AGENT_ID",
            "FLEET_AGENT_DISPLAY_NAME",
            "FLEET_API_BASE_URL",
            "SERVICE_BUS_NAMESPACE_FQDN",
            "KORE_LICK_HMAC_KEY",
        },
    },
}

WAVE_ENV_NAMES = {
    "FLEET_AGENT_KEY",
    "FLEET_AGENT_ID",
    "FLEET_AGENT_DISPLAY_NAME",
    "FLEET_API_BASE_URL",
    "SERVICE_BUS_NAMESPACE_FQDN",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
}
SENSITIVE_ENV_NAMES = {
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
}


class RunbookError(RuntimeError):
    pass


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "fleet.life.wave2.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "fleet-life-wave2-rollout-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def run(args: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def repo_root() -> Path:
    return Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parents[1]))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_parameters() -> dict[str, Any]:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is required")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parsed


def require_identity_and_confirmation() -> None:
    declared = os.getenv("KORENET_RUNBOOK_ID", "").strip()
    if declared != RUNBOOK_ID:
        raise RunbookError(f"runbook id mismatch: {declared!r}")
    phrase = os.getenv("KORENET_CONFIRMATION_PHRASE", "").strip()
    if phrase != EXPECTED_PHRASE:
        raise RunbookError("confirmation phrase mismatch")


def validate_intent(parameters: dict[str, Any]) -> None:
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    for flag in (
        "movesMoney",
        "financialExecution",
        "enablesPaymentRails",
        "linksVaults",
        "publishesEndpoints",
    ):
        if intent.get(flag, False) is not False:
            raise RunbookError(f"executionIntentObject.{flag} must be false")


def deployment_document(unit: dict[str, Any], text: str) -> dict[str, Any]:
    matches = []
    for document in yaml.safe_load_all(text):
        if not isinstance(document, dict) or document.get("kind") != "Deployment":
            continue
        metadata = document.get("metadata") or {}
        if (
            metadata.get("name") == unit["deployment"]
            and metadata.get("namespace") == unit["namespace"]
        ):
            matches.append(document)
    if len(matches) != 1:
        raise RunbookError(
            f"{unit['deployment']}: expected exactly one reviewed Deployment, found {len(matches)}"
        )
    return matches[0]


def container_document(
    unit: dict[str, Any], deployment: dict[str, Any]
) -> dict[str, Any]:
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    matches = [
        container
        for container in containers
        if isinstance(container, dict) and container.get("name") == unit["container"]
    ]
    if len(matches) != 1:
        raise RunbookError(
            f"{unit['deployment']}: expected exactly one container named {unit['container']}"
        )
    return matches[0]


def validate_image(unit: dict[str, Any], image: Any) -> str:
    if not isinstance(image, str) or not image:
        raise RunbookError(f"{unit['deployment']}: reviewed image is missing")
    expected_suffix = f"@{unit['imageDigest']}"
    if not image.startswith(unit["imageRepository"] + ":") or not image.endswith(
        expected_suffix
    ):
        raise RunbookError(
            f"{unit['deployment']}: reviewed image must be {unit['imageRepository']}:<immutable-tag>{expected_suffix}"
        )
    return image


def extract_wave_patch(
    unit: dict[str, Any], text: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    deployment = deployment_document(unit, text)
    container = container_document(unit, deployment)
    image = validate_image(unit, container.get("image"))
    env = container.get("env") or []
    if not isinstance(env, list):
        raise RunbookError(f"{unit['deployment']}: reviewed env is not a list")
    by_name = {
        item.get("name"): item
        for item in env
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    missing = sorted(unit["requiredEnv"] - set(by_name))
    if missing:
        raise RunbookError(
            f"{unit['deployment']}: reviewed manifest missing env {missing}"
        )
    if by_name["FLEET_AGENT_KEY"].get("value") != unit["agentKey"]:
        raise RunbookError(f"{unit['deployment']}: FLEET_AGENT_KEY mismatch")
    if by_name["FLEET_AGENT_ID"].get("value") != unit["agentId"]:
        raise RunbookError(f"{unit['deployment']}: FLEET_AGENT_ID mismatch")

    patch_env = []
    for item in env:
        if not isinstance(item, dict) or item.get("name") not in WAVE_ENV_NAMES:
            continue
        name = item["name"]
        if name in SENSITIVE_ENV_NAMES and "value" in item:
            raise RunbookError(
                f"{unit['deployment']}: sensitive env {name} must use valueFrom"
            )
        patch_env.append(copy.deepcopy(item))

    patch = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": unit["container"],
                            "image": image,
                            "env": patch_env,
                        }
                    ]
                }
            }
        }
    }
    evidence = {
        "image": image,
        "envNames": [item["name"] for item in patch_env],
    }
    return patch, evidence


def verify_request_binding(
    unit: dict[str, Any], request: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest_path = repo_root() / unit["manifest"]
    if not manifest_path.is_file():
        raise RunbookError(
            f"{unit['deployment']}: reviewed manifest missing at {unit['manifest']}"
        )
    actual_hash = sha256(manifest_path)
    declared_hash = str(request.get("manifestSha256", "")).strip().lower()
    if not SHA256_RE.fullmatch(declared_hash):
        raise RunbookError(
            f"{unit['deployment']}: manifestSha256 must be lowercase hex sha256"
        )
    if declared_hash != actual_hash:
        raise RunbookError(
            f"{unit['deployment']}: manifest hash mismatch declared={declared_hash[:16]} actual={actual_hash[:16]}"
        )
    declared_digest = str(request.get("imageDigest", "")).strip()
    if not DIGEST_RE.fullmatch(declared_digest):
        raise RunbookError(f"{unit['deployment']}: imageDigest must be sha256:<64 hex>")
    if declared_digest != unit["imageDigest"]:
        raise RunbookError(
            f"{unit['deployment']}: imageDigest does not match fixed wave-2 digest"
        )
    return extract_wave_patch(unit, manifest_path.read_text(encoding="utf-8"))


def require_existing_deployment(unit: dict[str, Any]) -> None:
    result = run(
        [
            "kubectl",
            "get",
            "deployment",
            unit["deployment"],
            "-n",
            unit["namespace"],
            "-o",
            "name",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"{unit['namespace']}/{unit['deployment']}: existing deployment required; refusing first install"
        )


def patch_payload(patch: dict[str, Any]) -> str:
    return json.dumps(patch, separators=(",", ":"))


def server_dry_run(unit: dict[str, Any], patch: dict[str, Any]) -> None:
    result = run(
        [
            "kubectl",
            "patch",
            "deployment",
            unit["deployment"],
            "-n",
            unit["namespace"],
            "--type=strategic",
            f"--patch={patch_payload(patch)}",
            "--dry-run=server",
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"{unit['deployment']}: server-side patch dry-run failed: {(result.stderr or result.stdout)[-500:]}"
        )


_SERVER_MANAGED_METADATA = (
    "resourceVersion",
    "uid",
    "creationTimestamp",
    "generation",
    "managedFields",
    "selfLink",
)
_SERVER_MANAGED_ANNOTATIONS = (
    "kubectl.kubernetes.io/last-applied-configuration",
    "deployment.kubernetes.io/revision",
)


def sanitise_snapshot(document: str) -> str:
    obj: dict[str, Any] = json.loads(document)
    obj.pop("status", None)
    metadata = obj.get("metadata")
    if isinstance(metadata, dict):
        for field in _SERVER_MANAGED_METADATA:
            metadata.pop(field, None)
        annotations = metadata.get("annotations")
        if isinstance(annotations, dict):
            for key in _SERVER_MANAGED_ANNOTATIONS:
                annotations.pop(key, None)
            if not annotations:
                metadata.pop("annotations", None)
    return json.dumps(obj, indent=2)


def snapshot_deployment(unit: dict[str, Any], directory: Path) -> Path:
    result = run(
        [
            "kubectl",
            "get",
            "deployment",
            unit["deployment"],
            "-n",
            unit["namespace"],
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(f"{unit['deployment']}: failed to snapshot deployment")
    path = directory / f"{unit['namespace']}-{unit['deployment']}.json"
    path.write_text(sanitise_snapshot(result.stdout), encoding="utf-8")
    return path


def apply_patch(unit: dict[str, Any], patch: dict[str, Any]) -> None:
    result = run(
        [
            "kubectl",
            "patch",
            "deployment",
            unit["deployment"],
            "-n",
            unit["namespace"],
            "--type=strategic",
            f"--patch={patch_payload(patch)}",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"{unit['deployment']}: patch failed: {(result.stderr or result.stdout)[-500:]}"
        )


def wait_rollout(unit: dict[str, Any]) -> None:
    result = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{unit['deployment']}",
            "-n",
            unit["namespace"],
            f"--timeout={ROLLOUT_TIMEOUT_SECONDS}s",
        ],
        timeout=ROLLOUT_TIMEOUT_SECONDS + 60,
    )
    if result.returncode != 0:
        raise RunbookError(
            f"{unit['deployment']}: rollout health gate failed: {(result.stderr or result.stdout)[-500:]}"
        )


def verify_live_patch(unit: dict[str, Any], patch: dict[str, Any]) -> None:
    result = run(
        [
            "kubectl",
            "get",
            "deployment",
            unit["deployment"],
            "-n",
            unit["namespace"],
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(f"{unit['deployment']}: failed to read patched deployment")
    deployment = json.loads(result.stdout)
    container = container_document(unit, deployment)
    expected_container = patch["spec"]["template"]["spec"]["containers"][0]
    if container.get("image") != expected_container["image"]:
        raise RunbookError(f"{unit['deployment']}: live image mismatch after patch")
    live_env = {
        item.get("name"): item
        for item in container.get("env") or []
        if isinstance(item, dict)
    }
    for expected in expected_container["env"]:
        if live_env.get(expected["name"]) != expected:
            raise RunbookError(
                f"{unit['deployment']}: live env {expected['name']} mismatch after patch"
            )


def rollbackDeployments(snapshots: list[tuple[dict[str, Any], Path]]) -> list[str]:
    outcomes = []
    for unit, path in reversed(snapshots):
        result = run(["kubectl", "apply", "-f", str(path)])
        outcomes.append(
            f"restore {unit['namespace']}/{unit['deployment']}: rc={result.returncode} {(result.stderr or result.stdout)[-300:]}"
        )
        if result.returncode == 0:
            wait = run(
                [
                    "kubectl",
                    "rollout",
                    "status",
                    f"deployment/{unit['deployment']}",
                    "-n",
                    unit["namespace"],
                    "--timeout=180s",
                ],
                timeout=240,
            )
            outcomes.append(
                f"restore-rollout {unit['namespace']}/{unit['deployment']}: rc={wait.returncode}"
            )
    return outcomes


def requested_units(
    parameters: dict[str, Any]
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    requested = parameters.get("units")
    if not isinstance(requested, list) or not requested:
        raise RunbookError("parameters.units must be a non-empty list")
    bound = []
    seen = set()
    for request in requested:
        if not isinstance(request, dict):
            raise RunbookError("each unit entry must be an object")
        name = str(request.get("name") or "")
        if name not in UNITS:
            raise RunbookError(f"unit outside wave-2 scope rejected: {name!r}")
        if name in seen:
            raise RunbookError(f"duplicate unit rejected: {name}")
        seen.add(name)
        bound.append((UNITS[name], request))
    return bound


def main() -> int:
    if os.getenv("RUNBOOK_DISABLE_FLEET_LIFE_WAVE2_ROLLOUT"):
        raise RunbookError(
            "runbook disabled via RUNBOOK_DISABLE_FLEET_LIFE_WAVE2_ROLLOUT"
        )
    require_identity_and_confirmation()
    parameters = load_parameters()
    validate_intent(parameters)
    bound = requested_units(parameters)
    execute = parameters.get("execute") is True

    verified: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for unit, request in bound:
        patch, evidence = verify_request_binding(unit, request)
        verified[unit["deployment"]] = (patch, evidence)
        emit(
            "info",
            "unit binding verified",
            unit=unit["deployment"],
            namespace=unit["namespace"],
            imageDigest=unit["imageDigest"],
            envNames=evidence["envNames"],
        )

    for unit, _request in bound:
        require_existing_deployment(unit)
        server_dry_run(unit, verified[unit["deployment"]][0])
        emit(
            "info",
            "server-side dry-run passed",
            unit=unit["deployment"],
            namespace=unit["namespace"],
        )

    if not execute:
        emit(
            "info",
            "fleet LIFE wave-2 rollout dry-run complete",
            mode="DRY_RUN",
            units=[
                {
                    "name": unit["deployment"],
                    "namespace": unit["namespace"],
                    **verified[unit["deployment"]][1],
                }
                for unit, _request in bound
            ],
        )
        return 0

    snapshots: list[tuple[dict[str, Any], Path]] = []
    patched: list[str] = []
    try:
        with tempfile.TemporaryDirectory(prefix="life-wave2-rollout-") as tmp:
            directory = Path(tmp)
            for unit, _request in bound:
                snapshots.append((unit, snapshot_deployment(unit, directory)))
                apply_patch(unit, verified[unit["deployment"]][0])
                patched.append(unit["deployment"])
                wait_rollout(unit)
                verify_live_patch(unit, verified[unit["deployment"]][0])
                emit(
                    "info",
                    "unit rollout healthy",
                    unit=unit["deployment"],
                    namespace=unit["namespace"],
                )
    except Exception as exc:
        outcomes = rollbackDeployments(snapshots)
        emit(
            "error",
            "fleet LIFE wave-2 rollout failed; snapshots restored",
            error=str(exc),
            patched=patched,
            rollback=outcomes,
        )
        raise RunbookError(f"rollout failed closed; rollback attempted: {exc}") from exc

    emit(
        "info",
        "fleet LIFE wave-2 rollout complete",
        mode="EXECUTE",
        units=[unit["deployment"] for unit, _request in bound],
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as exc:
        emit("error", "runbook failed closed", error=str(exc))
        raise SystemExit(2)

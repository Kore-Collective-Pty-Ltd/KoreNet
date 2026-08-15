#!/usr/bin/env python3
"""RB-PLATFORM-ROLLOUT-001: gated Tier-2 rollout of the KoreNet.Platform control plane.

Fail-closed, dry-run by default. Mirrors the KORENET_* env-var contract used by
`dispatchSimplePythonRunbook` in the runbook executor. This script performs NO money
movement and holds NO secrets — the pod reads its own secrets via Workload Identity +
Key Vault CSI. Live mutation requires params.execute === true AND an sha256-pinned
image digest (never a floating tag).

Execution plan (idempotent, health-gated) — matches docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml:
  1. apply-secretproviderclass  -> kubectl apply deploy/k8s/korenet-platform/secretproviderclass.yaml (no-op if absent)
  2. apply-workload             -> kubectl apply deploy/k8s/korenet-platform.yaml,
                                   then set image to {repo}@{digest} and (optionally) the
                                   ServiceAccount azure.workload.identity/client-id annotation
  3. rollout-status            -> kubectl rollout status deployment/korenet-platform (timeout)
  4. health-gate              -> HTTP GET https://platform.korenet.cloud/readyz expect 200
  5. rollback-on-failure      -> kubectl rollout undo on rollout/health failure
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

RUNBOOK_ID = "RB-PLATFORM-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

NAMESPACE = "korenet-copilot"
DEPLOYMENT = "korenet-platform"
SERVICE_ACCOUNT = "korenet-platform-sa"
IMAGE_REPOSITORY = "korenetsacr.azurecr.io/platform/korenet-platform"
HEALTH_URL = "https://platform.korenet.cloud/readyz"

WORKLOAD_MANIFEST = os.path.join("deploy", "k8s", "korenet-platform.yaml")
SECRET_PROVIDER_MANIFEST = os.path.join("deploy", "k8s", "korenet-platform", "secretproviderclass.yaml")

DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
# UAMI client-id is a GUID identifier (not a secret).
UAMI_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

ROLLOUT_TIMEOUT = "180s"


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "platform.controlplane.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def health_check(url: str) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310 - fixed https health URL
            code = resp.getcode()
            return code == 200, f"HTTP {code}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001 - report any reachability failure verbatim
        return False, f"unreachable: {exc}"


def main() -> int:  # noqa: C901 - linear gated plan, kept explicit for auditability
    repo_root = os.environ.get("REPO_ROOT", os.getcwd())
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    # --- Gates -------------------------------------------------------------
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4
    if not isinstance(params, dict):
        emit("REJECTED", correlation_id, "parameters must be a JSON object")
        return 4

    image_digest = params.get("imageDigest")
    uami_client_id = params.get("uamiClientId")
    execute = params.get("execute") is True

    # image-digest-pinned gate (failClosedOnUnset)
    if not isinstance(image_digest, str) or not DIGEST_RE.fullmatch(image_digest):
        emit(
            "REJECTED",
            correlation_id,
            "imageDigest must be a pinned digest 'sha256:<64-hex>' (never a floating tag)",
        )
        return 5
    # uamiClientId is optional; when provided it must be a GUID identifier.
    if uami_client_id is not None and (
        not isinstance(uami_client_id, str) or not UAMI_RE.fullmatch(uami_client_id)
    ):
        emit("REJECTED", correlation_id, "uamiClientId, when set, must be a UAMI client-id GUID")
        return 5

    full_image = f"{IMAGE_REPOSITORY}@{image_digest}"
    workload_abs = os.path.join(repo_root, WORKLOAD_MANIFEST)
    secret_abs = os.path.join(repo_root, SECRET_PROVIDER_MANIFEST)

    if not os.path.exists(workload_abs):
        emit("FAILED", correlation_id, f"Workload manifest not found: {WORKLOAD_MANIFEST}")
        return 6

    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "serviceAccount": SERVICE_ACCOUNT,
        "image": full_image,
        "uamiClientId": uami_client_id or "(unchanged)",
        "manifest": WORKLOAD_MANIFEST,
        "secretProviderClass": SECRET_PROVIDER_MANIFEST if os.path.exists(secret_abs) else "(absent -> no-op)",
        "healthGate": HEALTH_URL,
        "rolloutTimeout": ROLLOUT_TIMEOUT,
    }

    # --- Dry run (default) -------------------------------------------------
    if not execute:
        emit("COMPLETED", correlation_id, "Platform rollout dry-run completed", mode="DRY_RUN", plan=plan)
        return 0

    # --- Step 1: secretproviderclass (no-op if absent) --------------------
    if os.path.exists(secret_abs):
        spc = run(["kubectl", "apply", "-f", secret_abs, "-n", NAMESPACE])
        if spc.returncode != 0:
            emit("FAILED", correlation_id, "Failed to apply SecretProviderClass", stderr=spc.stderr[-2000:])
            return 7

    # --- Capture prior image for rollback safety --------------------------
    pre = run(["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"])
    previous_image = ""
    container_name = DEPLOYMENT
    if pre.returncode == 0:
        try:
            dep = json.loads(pre.stdout)
            container = dep["spec"]["template"]["spec"]["containers"][0]
            container_name = container.get("name", DEPLOYMENT)
            previous_image = container.get("image", "")
        except (json.JSONDecodeError, KeyError, IndexError):
            previous_image = ""

    # --- Step 2: apply workload manifest ----------------------------------
    apply = run(["kubectl", "apply", "-f", workload_abs])
    if apply.returncode != 0:
        emit("FAILED", correlation_id, "Failed to apply workload manifest", stderr=apply.stderr[-2000:])
        return 8

    # Pin the image to the immutable digest.
    set_img = run(
        ["kubectl", "set", "image", f"deployment/{DEPLOYMENT}", f"{container_name}={full_image}", "-n", NAMESPACE]
    )
    if set_img.returncode != 0:
        emit("FAILED", correlation_id, "Failed to set pinned image", stderr=set_img.stderr[-2000:])
        return 8

    # Optionally set the Workload Identity client-id on the ServiceAccount.
    if isinstance(uami_client_id, str):
        annotate = run(
            [
                "kubectl",
                "annotate",
                "serviceaccount",
                SERVICE_ACCOUNT,
                f"azure.workload.identity/client-id={uami_client_id}",
                "-n",
                NAMESPACE,
                "--overwrite",
            ]
        )
        if annotate.returncode != 0:
            emit("FAILED", correlation_id, "Failed to annotate ServiceAccount", stderr=annotate.stderr[-2000:])
            return 8

    # --- Step 3: rollout status -------------------------------------------
    status = run(
        ["kubectl", "rollout", "status", f"deployment/{DEPLOYMENT}", "-n", NAMESPACE, f"--timeout={ROLLOUT_TIMEOUT}"],
        timeout=300,
    )

    # --- Step 4: health gate ----------------------------------------------
    health_ok, health_detail = (False, "skipped")
    if status.returncode == 0:
        health_ok, health_detail = health_check(HEALTH_URL)

    # --- Step 5: rollback on failure --------------------------------------
    if status.returncode != 0 or not health_ok:
        undo = run(["kubectl", "rollout", "undo", f"deployment/{DEPLOYMENT}", "-n", NAMESPACE])
        run(["kubectl", "rollout", "status", f"deployment/{DEPLOYMENT}", "-n", NAMESPACE, "--timeout=180s"], timeout=240)
        emit(
            "FAILED",
            correlation_id,
            "Rollout or health gate failed; deployment rolled back",
            mode="EXECUTE",
            image=full_image,
            previousImage=previous_image,
            rolloutRc=status.returncode,
            healthGate=health_detail,
            rollbackRc=undo.returncode,
            stderr=status.stderr[-2000:],
        )
        return 9

    emit(
        "COMPLETED",
        correlation_id,
        "Platform control plane rolled out and healthy",
        mode="EXECUTE",
        image=full_image,
        healthGate=health_detail,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Governed dormant deployment of the FNB sovereign edge.

Success is the workload running and correctly reporting NOT ready. That proves
the image and the fail-closed transport gate before any FNB credential exists.
A ready edge is treated as a failure here, because it would mean credentials
were projected outside this runbook.

Scope is the fnb-edge workload only. Publishing the edge (ingress) and switching
KoreNet.API onto it (FnbApi:UseSovereignStack) are separate gated changes.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-FNB-EDGE-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "DEPLOY_FNB_EDGE_DORMANT"
NAMESPACE = "korenet"
DEPLOYMENT = "fnb-edge"
SERVICE = "fnb-edge"
SERVICE_ACCOUNT = "fnb-edge"
IMAGE_REPOSITORY = "korenetsacr.azurecr.io/fnb-edge"
MANIFEST_REL = Path("services") / "fnb-edge" / "k8s.yaml"
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
ROLLOUT_TIMEOUT_SECONDS = 180
PROBE_ATTEMPTS = 20
PROBE_DELAY_SECONDS = 5


class RunbookError(RuntimeError):
    """Fail-closed FNB edge deployment error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "fnb.edge.deploy",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "fnb-edge-deploy-runbook",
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


def load_parameters() -> dict[str, Any]:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is required (fail-closed)")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from exc
    if not isinstance(parsed, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parsed


def require_identity() -> None:
    declared = os.getenv("KORENET_RUNBOOK_ID", "").strip()
    if declared and declared != RUNBOOK_ID:
        raise RunbookError(
            f"runbook id mismatch: executor dispatched {declared!r} to {RUNBOOK_ID}"
        )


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
    ):
        if intent.get(flag, False) is not False:
            raise RunbookError(f"executionIntentObject.{flag} must be false")


def verify_manifest(parameters: dict[str, Any]) -> tuple[Path, str]:
    declared = str(parameters.get("manifestSha256", "")).strip().lower()
    if not SHA256_RE.match(declared):
        raise RunbookError("manifestSha256 must be a lowercase hex sha256")
    manifest = repo_root() / MANIFEST_REL
    if not manifest.is_file():
        raise RunbookError(f"manifest not found: {MANIFEST_REL}")
    actual = hashlib.sha256(manifest.read_bytes()).hexdigest()
    if actual != declared:
        raise RunbookError(
            "manifest sha256 mismatch: the approved artifact is not the one on disk"
        )
    return manifest, actual


def verify_image_digest(parameters: dict[str, Any], manifest: Path) -> str:
    declared = str(parameters.get("imageDigest", "")).strip().lower()
    if not DIGEST_RE.match(declared):
        raise RunbookError("imageDigest must be sha256:<64 hex>")
    text = manifest.read_text(encoding="utf-8")
    pinned = f"{IMAGE_REPOSITORY}@{declared}"
    if pinned not in text:
        raise RunbookError("manifest does not pin the approved immutable image digest")
    if re.search(rf"{re.escape(IMAGE_REPOSITORY)}:[\w.\-]+", text):
        raise RunbookError(
            "manifest references a mutable image tag; only a digest is permitted"
        )
    return declared


def forbid_ingress(manifest: Path) -> None:
    """The edge must not become publicly routable through this runbook."""
    for document in manifest.read_text(encoding="utf-8").split("\n---"):
        if re.search(r"^\s*kind:\s*Ingress\s*$", document, re.MULTILINE):
            raise RunbookError(
                "manifest contains an Ingress; publishing is out of scope"
            )


def snapshot(kind: str, name: str) -> dict[str, Any] | None:
    result = run(["kubectl", "-n", NAMESPACE, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def server_side_dry_run(manifest: Path) -> None:
    result = run(
        ["kubectl", "-n", NAMESPACE, "apply", "--dry-run=server", "-f", str(manifest)]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"server-side dry-run rejected the manifest: {result.stderr.strip()}"
        )
    emit("INFO", "server-side dry-run accepted", output=result.stdout.strip())


def probe(path: str) -> tuple[int, dict[str, Any] | None]:
    """Probe the service from inside the cluster via a short-lived pod."""
    result = run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "run",
            f"fnb-edge-probe-{int(time.time())}",
            "--rm",
            "-i",
            "--restart=Never",
            "--image=curlimages/curl:8.10.1",
            "--quiet",
            "--command",
            "--",
            "curl",
            "-sS",
            "-o",
            "-",
            "-w",
            "\\n%{http_code}",
            "--max-time",
            "10",
            f"http://{SERVICE}.{NAMESPACE}.svc.cluster.local:8080{path}",
        ],
        timeout=120,
    )
    lines = [line for line in result.stdout.strip().splitlines() if line]
    if not lines:
        return 0, None
    try:
        status = int(lines[-1])
    except ValueError:
        return 0, None
    body: dict[str, Any] | None = None
    if len(lines) > 1:
        try:
            body = json.loads("".join(lines[:-1]))
        except json.JSONDecodeError:
            body = None
    return status, body


def verify_dormant() -> dict[str, Any]:
    """Liveness healthy; readiness reports degraded (200) with named gaps.

    Owner directive 2026-09-30: a missing credential degrades the edge — it
    must never take the pod out of service. `degraded` + unmetRequirements is
    the expected dormant terminal state; per-request FNB calls still refuse
    closed and emit the universal-settlement reroute signal.
    """
    health_status = 0
    for _ in range(PROBE_ATTEMPTS):
        health_status, _ = probe("/health")
        if health_status == 200:
            break
        time.sleep(PROBE_DELAY_SECONDS)
    if health_status != 200:
        raise RunbookError(
            f"/health did not become healthy (last status {health_status})"
        )

    ready_status, body = probe("/readyz")
    if ready_status != 200:
        raise RunbookError(
            f"/readyz returned {ready_status}, expected 200 (degraded). A "
            "non-200 readyz means the pod is down, not dormant."
        )
    if not isinstance(body, dict):
        raise RunbookError("/readyz did not return a JSON body")
    if body.get("status") == "ready":
        raise RunbookError(
            "/readyz reports fully ready while dormant: credentials were "
            "projected outside the vault boundary"
        )
    if body.get("status") != "degraded":
        raise RunbookError("/readyz status field is not 'degraded'")
    if body.get("degraded") is not True:
        raise RunbookError("/readyz does not flag degraded while dormant")
    if body.get("transportConfigured") is not False:
        raise RunbookError("/readyz reports transport configured while dormant")
    if body.get("transportMode") != "none":
        raise RunbookError("/readyz transportMode is not 'none' while dormant")
    if not body.get("unmetRequirements"):
        raise RunbookError("/readyz did not name any unmet requirements")
    return body


def rollback(prior: dict[str, dict[str, Any] | None]) -> None:
    for kind, name in (
        ("deployment", DEPLOYMENT),
        ("service", SERVICE),
        ("serviceaccount", SERVICE_ACCOUNT),
    ):
        previous = prior.get(kind)
        if previous is None:
            run(
                ["kubectl", "-n", NAMESPACE, "delete", kind, name, "--ignore-not-found"]
            )
            emit(
                "HIGH",
                "rolled back by deleting newly created resource",
                kind=kind,
                name=name,
            )
        else:
            restore = subprocess.run(
                ["kubectl", "-n", NAMESPACE, "apply", "-f", "-"],
                input=json.dumps(previous),
                capture_output=True,
                text=True,
                timeout=120,
            )
            emit(
                "HIGH",
                "rolled back by restoring exact prior resource",
                kind=kind,
                name=name,
                restored=restore.returncode == 0,
            )


def main() -> int:
    require_identity()
    parameters = load_parameters()
    validate_intent(parameters)

    manifest, manifest_sha = verify_manifest(parameters)
    image_digest = verify_image_digest(parameters, manifest)
    forbid_ingress(manifest)
    emit(
        "INFO",
        "artifact bindings verified",
        manifestSha256=manifest_sha,
        imageDigest=image_digest,
    )

    server_side_dry_run(manifest)

    execute = parameters.get("execute", False) is True
    if not execute:
        emit(
            "INFO",
            "DRY_RUN complete; no cluster state changed",
            status="DRY_RUN",
            wouldDeploy={"namespace": NAMESPACE, "deployment": DEPLOYMENT},
        )
        return 0

    if os.getenv("KORENET_CONFIRMATION_PHRASE", "").strip() != CONFIRMATION:
        raise RunbookError("confirmation phrase missing or incorrect (fail-closed)")

    prior = {
        "deployment": snapshot("deployment", DEPLOYMENT),
        "service": snapshot("service", SERVICE),
        "serviceaccount": snapshot("serviceaccount", SERVICE_ACCOUNT),
    }

    applied = run(["kubectl", "-n", NAMESPACE, "apply", "-f", str(manifest)])
    if applied.returncode != 0:
        raise RunbookError(f"apply failed: {applied.stderr.strip()}")
    emit("INFO", "manifest applied", output=applied.stdout.strip())

    try:
        rollout = run(
            [
                "kubectl",
                "-n",
                NAMESPACE,
                "rollout",
                "status",
                f"deployment/{DEPLOYMENT}",
                f"--timeout={ROLLOUT_TIMEOUT_SECONDS}s",
            ],
            timeout=ROLLOUT_TIMEOUT_SECONDS + 60,
        )
        # A degraded edge reports readyz 200/"degraded" (owner directive
        # 2026-09-30): the pod stays in service; readyz content is the signal.
        emit("INFO", "rollout observed", completed=rollout.returncode == 0)
        readyz = verify_dormant()
    except Exception as exc:
        emit("CRITICAL", "verification failed; rolling back", error=str(exc))
        rollback(prior)
        raise

    emit(
        "INFO",
        "FNB edge deployed in dormant mode and correctly reporting degraded",
        status="COMPLETED",
        namespace=NAMESPACE,
        deployment=DEPLOYMENT,
        imageDigest=image_digest,
        unmetRequirements=readyz.get("unmetRequirements"),
        edgePublished=False,
        useSovereignStackEnabled=False,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "runbook failed closed", error=str(error), status="FAILED")
        raise SystemExit(1)

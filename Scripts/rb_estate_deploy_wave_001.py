#!/usr/bin/env python3
"""Governed dormant deployment wave for estate units with authored manifests.

Deploys a fixed, declared set of service workloads in DORMANT posture: pods run
with no ingress publication and no traffic cut-over. Success is the workloads
running and reporting health per their own readiness semantics; nothing here
moves money, publishes endpoints, or touches secrets, vaults, or financial
state.

Modelled on RB-FNB-EDGE-DEPLOY-001: every unit is bound to a caller-supplied
manifest sha256 and immutable image digest. A unit whose manifest hash or
digest does not match is skipped fail-closed; the wave never substitutes
mutable tags at apply time — rendered manifests always pin repo@sha256:digest.

dryRun (default, execute absent/false):
  * validates manifest hash + digest binding per unit
  * renders manifests with digest-pinned images
  * kubectl apply --dry-run=server per unit (falls back to --dry-run=client and
    says so honestly when the API is unreachable)
  * reports per-unit READY/NOT-READY — mutates nothing

execute=true:
  * same validation, then kubectl apply per unit, rollout-status wait, pod
    health probe; on failure the unit's applied objects are deleted (first
    deploy rollback = removal) and the wave halts fail-closed.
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

RUNBOOK_ID = "RB-ESTATE-DEPLOY-WAVE-001"
REQUESTED_ACTION = "DEPLOY_ESTATE_WAVE_DORMANT"
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
WI_CLIENT_ID_PLACEHOLDER = "${WORKLOAD_IDENTITY_CLIENT_ID}"
# Any ${VAR} left after rendering. kubectl apply stores it verbatim, so an
# unrendered template becomes a literal annotation value (this is how
# default/credential-lifecycle-sa and default/sentinel-web-app-sa ended up
# annotated azure.workload.identity/client-id: "${WORKLOAD_IDENTITY_CLIENT_ID}").
UNRENDERED_PLACEHOLDER_RE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")
ROLLOUT_TIMEOUT_SECONDS = 300
POD_PROBE_ATTEMPTS = 24
POD_PROBE_DELAY_SECONDS = 5

# Fixed wave scope — only these units may ever be touched. Everything else in
# the cluster is out of bounds by construction. fnb-edge is covered by
# RB-FNB-EDGE-DEPLOY-001; fnb-bank-node is excluded because its authored
# manifest publishes an Ingress (separate governed change).
WAVE_UNITS: list[dict[str, Any]] = [
    {
        "unit": "bank-node",
        "namespace": "korenet",
        "manifest": "services/bank-node/k8s.yaml",
        "deployment": "bank-node",
        "imageRepo": "korenetsacr.azurecr.io/bank-node",
        "imageDigest": "sha256:70f1d837d2d4a46acee80b8fd2183865515f43069f8e61709476cd0e2b954538",
    },
    {
        "unit": "fnb-agent-node",
        "namespace": "korenet",
        "manifest": "services/fnb-agent-node/k8s.yaml",
        "deployment": "fnb-agent-node",
        "imageRepo": "korenetsacr.azurecr.io/fnb-agent-node",
        "imageDigest": "sha256:ed1944bd7b610b9a6fe7847ffa3fec012ff4db89751f8fc69b1f34aeb0027e7a",
    },
    {
        "unit": "fnb-qa-harness",
        "namespace": "korenet",
        "manifest": "services/fnb-qa-harness/k8s.yaml",
        "deployment": "fnb-qa-harness",
        "imageRepo": "korenetsacr.azurecr.io/fnb-qa-harness",
        "imageDigest": "sha256:b1cb98a3bfb3d919449241d0cbdae880e326622061a39da481f03be18c02164c",
        # SecretProviderClass mounts a CSI secret object; pods may stay
        # ContainerCreating until the vault object exists — degraded is an
        # accepted dormant outcome, reported not hidden.
        "expectDegraded": True,
    },
    {
        "unit": "korekyc-register-sync",
        "namespace": "default",
        "manifest": "services/korekyc-register-sync/k8s.yaml",
        "deployment": "korekyc-register-sync",
        "imageRepo": "korenetsacr.azurecr.io/korekyc-register-sync",
        "imageDigest": "sha256:88c1f4dc04f0155a5d92f4ffc808e01f75780de871a1ad3d4b8e98376b55c324",
    },
    {
        "unit": "payment-confirmation-fabric",
        "namespace": "default",
        "manifest": "services/payment-confirmation-fabric/k8s.yaml",
        "deployment": "payment-confirmation-ledger-bridge",
        "imageRepo": "korenetsacr.azurecr.io/payment-confirmation-fabric",
        "imageDigest": "sha256:9e7427fd65c0219943736f8b5ff6a7a45026c4461345ba7a687045ee19dbc0f4",
    },
    {
        "unit": "swift-gpi-oracle",
        "namespace": "korenet",
        "manifest": "services/swift-gpi-oracle/k8s.yaml",
        "deployment": "korenet-swift-gpi",
        "imageRepo": "korenetsacr.azurecr.io/swift-gpi-oracle",
        "imageDigest": "sha256:5e9a190929c77211dba3893db7f04aea36019c4e0648916bfe6aad3158d32bf6",
    },
    # Wave 2 — root-module units with authored manifests + resolved digests.
    # Manifests carry :latest; the renderer pins repo@digest at apply time.
    # (77.7.7 is the estate release tag where :latest does not exist.)
    {
        "unit": "CardManagementPortal.Module",
        "namespace": "default",
        "manifest": "CardManagementPortal.Module/k8s.yaml",
        "deployment": "cardportal",
        "imageRepo": "korenetsacr.azurecr.io/korenet/cardportal",
        "imageDigest": "sha256:1ac33f7f09eb75f358b2b21ef834973b6f1efc798da1897f5b1fd514f64cd01c",
    },
    {
        "unit": "CredentialLifecycle.Host",
        "namespace": "default",
        "manifest": "CredentialLifecycle.Host/k8s.yaml",
        "deployment": "credential-lifecycle",
        "imageRepo": "korenetsacr.azurecr.io/credential-lifecycle",
        "imageDigest": "sha256:345457777e99e3bb7cafadc684cbef7da1fe1f9f181197c0dd4fe89efb96a08f",
    },
    {
        "unit": "FX.Module",
        "namespace": "default",
        "manifest": "FX.Module/k8s.yaml",
        "deployment": "fx",
        "imageRepo": "korenetsacr.azurecr.io/fx",
        "imageDigest": "sha256:47b7c1b77e092704dd941d6bd1ea888061b1964d8ee556ecf1fac5ecac521b60",
    },
    {
        "unit": "GBCC.PerBankAutomation.Module",
        "namespace": "default",
        "manifest": "GBCC.PerBankAutomation.Module/k8s.yaml",
        "deployment": "gbcc",
        "imageRepo": "korenetsacr.azurecr.io/korenet/gbcc",
        "imageDigest": "sha256:ebb1b2001e04fa47f190b49099a41bd5d4091e4c5564b349c508febe919d92ca",
    },
    {
        "unit": "KoreNet.StripeWebhook",
        "namespace": "default",
        "manifest": "KoreNet.StripeWebhook/k8s.yaml",
        "deployment": "stripehook",
        "imageRepo": "korenetsacr.azurecr.io/stripehook",
        "imageDigest": "sha256:298a183d044e78e8238d10e14ead5249224e05e2d01b6197ff81a13fcc78d182",
    },
    {
        "unit": "SentinelWebApi",
        "namespace": "default",
        "manifest": "SentinelWebApi/k8s.yaml",
        "deployment": "sentinel-web-api",
        "imageRepo": "korenetsacr.azurecr.io/sentinel-web-api",
        "imageDigest": "sha256:6c1f3cdbe0b32cf9826f2a1621d0c45412dac0558d86424dbb02a41a0c7fc5e7",
    },
    {
        "unit": "SentinelWebApp",
        "namespace": "default",
        "manifest": "SentinelWebApp/k8s.yaml",
        "deployment": "sentinel-web-app",
        "imageRepo": "korenetsacr.azurecr.io/sentinel-web-app",
        "imageDigest": "sha256:04f76532e616ce1d0e51d33afe2a713369c8235b1010ae16222d1763ee991835",
    },
]

ALLOWED_KINDS = {
    "ServiceAccount",
    "ConfigMap",
    "Deployment",
    "Service",
    "PodDisruptionBudget",
    "NetworkPolicy",
    "Role",
    "RoleBinding",
    "SecretProviderClass",
}
FORBIDDEN_KINDS = {"Ingress", "Secret", "Job", "CronJob", "DaemonSet"}


class RunbookError(RuntimeError):
    """Fail-closed estate deploy wave error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "estate.deploy.wave",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "estate-deploy-wave-runbook",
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
        "publishesEndpoints",
    ):
        if intent.get(flag, False) is not False:
            raise RunbookError(f"executionIntentObject.{flag} must be false")


def _doc_kind_blocks(text: str) -> list[tuple[str, str]]:
    """Split a multi-doc YAML manifest into (kind, body) pairs without a YAML
    dependency — kinds are detected on top-level 'kind:' lines."""
    docs: list[list[str]] = [[]]
    for line in text.splitlines():
        if line.strip() == "---":
            docs.append([])
            continue
        docs[-1].append(line)
    out: list[tuple[str, str]] = []
    for doc in docs:
        body = "\n".join(doc)
        m = re.search(r"(?m)^kind:\s*([A-Za-z]+)\s*$", body)
        if m:
            out.append((m.group(1), body))
    return out


def _substitute_workload_identity(
    unit: dict[str, Any], text: str, client_id: str | None
) -> str:
    """Render the workload-identity client-id placeholder, fail-closed.

    The client id is per unit and must come from the caller-declared unit
    (``workloadIdentityClientId``) — there is no fleet default, because the
    identity must carry a federated credential for this unit's ServiceAccount
    subject or token exchange fails (AADSTS70021).
    """
    if WI_CLIENT_ID_PLACEHOLDER not in text:
        return text
    cid = (client_id or "").strip()
    if not GUID_RE.match(cid):
        raise RunbookError(
            f"{unit['unit']}: manifest carries {WI_CLIENT_ID_PLACEHOLDER} but the "
            "declared unit has no valid workloadIdentityClientId (GUID) — refusing "
            "to apply the placeholder literally"
        )
    return text.replace(WI_CLIENT_ID_PLACEHOLDER, cid)


def render_unit_manifest(
    unit: dict[str, Any], text: str, wi_client_id: str | None = None
) -> tuple[str, dict[str, Any]]:
    """Validate doc kinds, render the workload-identity client id, and pin the
    deployment image to the declared digest."""
    text = _substitute_workload_identity(unit, text, wi_client_id)
    docs = _doc_kind_blocks(text)
    kinds = [k for k, _ in docs]
    forbidden = [k for k in kinds if k in FORBIDDEN_KINDS]
    if forbidden:
        raise RunbookError(
            f"{unit['unit']}: manifest contains forbidden kinds {forbidden} "
            "(dormant wave never publishes ingress/secrets/workload controllers)"
        )
    disallowed = [k for k in kinds if k not in ALLOWED_KINDS]
    if disallowed:
        raise RunbookError(
            f"{unit['unit']}: manifest contains kinds outside wave scope {disallowed}"
        )
    digest_ref = f"{unit['imageRepo']}@{unit['imageDigest']}"
    rendered_docs: list[str] = []
    pinned = False
    for kind, body in docs:
        if kind == "Deployment":
            # Pin any image line referencing this repo to the immutable digest.
            def _pin(m: re.Match[str]) -> str:
                nonlocal pinned
                repo = m.group("repo")
                if repo != unit["imageRepo"]:
                    return m.group(0)
                pinned = True
                return f"image: {digest_ref}"

            body = re.sub(
                r"image:\s*(?P<repo>[^\s@:\"]+)(:[^\s@\"]+)?(@sha256:[a-f0-9]{64})?",
                _pin,
                body,
            )
        rendered_docs.append(body)
    if not pinned:
        raise RunbookError(
            f"{unit['unit']}: no container image references {unit['imageRepo']} "
            "— digest cannot be bound"
        )
    rendered = "\n---\n".join(rendered_docs)
    leftover = sorted(set(UNRENDERED_PLACEHOLDER_RE.findall(rendered)))
    if leftover:
        raise RunbookError(
            f"{unit['unit']}: unsubstituted placeholder(s) {leftover} after render "
            "— refusing to apply them literally"
        )
    return rendered, {"kinds": kinds}


def verify_unit(unit: dict[str, Any], declared: dict[str, Any]) -> dict[str, Any]:
    manifest = repo_root() / unit["manifest"]
    if not manifest.exists():
        raise RunbookError(f"{unit['unit']}: manifest missing at {unit['manifest']}")
    raw = manifest.read_bytes()
    actual_sha = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8")
    declared_sha = str(declared.get("manifestSha256", "")).strip().lower()
    if not SHA256_RE.match(declared_sha):
        raise RunbookError(
            f"{unit['unit']}: manifestSha256 must be lowercase hex sha256"
        )
    if actual_sha != declared_sha:
        raise RunbookError(
            f"{unit['unit']}: manifest hash mismatch "
            f"(declared {declared_sha[:16]}…, actual {actual_sha[:16]}…)"
        )
    declared_digest = str(declared.get("imageDigest", "")).strip()
    if not DIGEST_RE.match(declared_digest):
        raise RunbookError(f"{unit['unit']}: imageDigest must be sha256:<64 hex>")
    if declared_digest != unit["imageDigest"]:
        raise RunbookError(
            f"{unit['unit']}: imageDigest mismatch — wave pins "
            f"{unit['imageDigest'][:24]}…, declared {declared_digest[:24]}…"
        )
    rendered, info = render_unit_manifest(
        unit, text, declared.get("workloadIdentityClientId")
    )
    return {"rendered": rendered, **info}


def existing_deployment(unit: dict[str, Any]) -> bool:
    p = run(
        [
            "kubectl",
            "-n",
            unit["namespace"],
            "get",
            "deployment",
            unit["deployment"],
            "-o",
            "name",
        ]
    )
    return p.returncode == 0


def dry_run_unit(unit: dict[str, Any], rendered: str) -> dict[str, Any]:
    fd, tmp = None, None
    try:
        import tempfile

        fd, tmp = tempfile.mkstemp(suffix=".yaml", prefix="estate-wave-")
        os.write(fd, rendered.encode("utf-8"))
        os.close(fd)
        fd = None
        p = run(["kubectl", "apply", "--dry-run=server", "-f", tmp])
        mode = "server"
        if p.returncode != 0:
            p2 = run(["kubectl", "apply", "--dry-run=client", "-f", tmp])
            if p2.returncode == 0:
                p, mode = p2, "client"
        return {
            "unit": unit["unit"],
            "dryRunMode": mode,
            "ok": p.returncode == 0,
            "detail": (p.stdout or p.stderr).strip()[:400],
        }
    finally:
        if fd is not None:
            os.close(fd)
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def apply_unit(unit: dict[str, Any], rendered: str) -> dict[str, Any]:
    fd, tmp = None, None
    try:
        import tempfile

        fd, tmp = tempfile.mkstemp(suffix=".yaml", prefix="estate-wave-")
        os.write(fd, rendered.encode("utf-8"))
        os.close(fd)
        fd = None
        p = run(["kubectl", "apply", "-f", tmp])
        if p.returncode != 0:
            raise RunbookError(
                f"{unit['unit']}: apply failed: {p.stderr.strip()[:300]}"
            )
        wait = run(
            [
                "kubectl",
                "-n",
                unit["namespace"],
                "rollout",
                "status",
                f"deployment/{unit['deployment']}",
                f"--timeout={ROLLOUT_TIMEOUT_SECONDS}s",
            ],
            timeout=ROLLOUT_TIMEOUT_SECONDS + 60,
        )
        healthy = wait.returncode == 0
        restarts = 0
        sel = run(
            [
                "kubectl",
                "-n",
                unit["namespace"],
                "get",
                "deployment",
                unit["deployment"],
                "-o",
                "jsonpath={.spec.selector.matchLabels}",
            ]
        )
        selector = ""
        if sel.returncode == 0 and sel.stdout.strip():
            try:
                selector = ",".join(
                    f"{k}={v}" for k, v in json.loads(sel.stdout).items()
                )
            except json.JSONDecodeError:
                selector = ""
        for _ in range(POD_PROBE_ATTEMPTS):
            args = ["kubectl", "-n", unit["namespace"], "get", "pods"]
            if selector:
                args += ["-l", selector]
            args += [
                "-o",
                "jsonpath={.items[*].status.containerStatuses[*].restartCount}",
            ]
            pods = run(args)
            if pods.returncode == 0 and pods.stdout.strip():
                restarts = max(int(x) for x in pods.stdout.split() if x.isdigit())
                break
            time.sleep(POD_PROBE_DELAY_SECONDS)
        degraded = unit.get("expectDegraded") and not healthy
        ok = healthy or degraded
        return {
            "unit": unit["unit"],
            "applied": True,
            "rolloutHealthy": healthy,
            "expectDegraded": bool(unit.get("expectDegraded")),
            "containerRestarts": restarts,
            "ok": ok,
            "detail": (wait.stdout or wait.stderr).strip()[:400],
        }
    finally:
        if fd is not None:
            os.close(fd)
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def rollback_unit(unit: dict[str, Any], rendered: str) -> None:
    """First-deploy rollback: remove exactly the objects this wave applied."""
    import tempfile

    fd, tmp = tempfile.mkstemp(suffix=".yaml", prefix="estate-wave-rb-")
    try:
        os.write(fd, rendered.encode("utf-8"))
        os.close(fd)
        run(["kubectl", "delete", "-f", tmp, "--ignore-not-found=true"])
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main() -> int:
    if os.getenv("RUNBOOK_DISABLE_ESTATE_DEPLOY_WAVE"):
        raise RunbookError("runbook disabled via RUNBOOK_DISABLE_ESTATE_DEPLOY_WAVE")
    require_identity()
    parameters = load_parameters()
    validate_intent(parameters)

    requested = parameters.get("units")
    if not isinstance(requested, list) or not requested:
        raise RunbookError("parameters.units must be a non-empty list")
    by_name = {u["unit"]: u for u in WAVE_UNITS}
    unknown = [u.get("name") for u in requested if u.get("name") not in by_name]
    if unknown:
        raise RunbookError(f"units outside wave scope rejected: {unknown}")
    execute = parameters.get("execute") is True
    emit(
        "info",
        "estate deploy wave start",
        units=[u.get("name") for u in requested],
        execute=execute,
    )

    verified: dict[str, dict[str, Any]] = {}
    for req in requested:
        name = req["name"]
        unit = by_name[name]
        verified[name] = verify_unit(unit, req)
        emit(
            "info",
            "unit bindings verified",
            unit=name,
            manifestSha256=req["manifestSha256"][:16],
            imageDigest=unit["imageDigest"][:24],
        )

    results = []
    failure = None
    for req in requested:
        name = req["name"]
        unit = by_name[name]
        rendered = verified[name]["rendered"]
        if existing_deployment(unit):
            emit(
                "warning",
                "deployment already exists — skipping create",
                unit=name,
                namespace=unit["namespace"],
            )
            results.append({"unit": name, "skipped": "deployment-exists", "ok": True})
            continue
        if not execute:
            res = dry_run_unit(unit, rendered)
            results.append(res)
            emit(
                "info" if res["ok"] else "error",
                "unit dry-run",
                unit=name,
                dryRunMode=res["dryRunMode"],
                ok=res["ok"],
            )
            continue
        try:
            res = apply_unit(unit, rendered)
        except RunbookError as exc:
            emit("error", "unit apply failed — rolling back", unit=name, error=str(exc))
            rollback_unit(unit, rendered)
            failure = str(exc)
            break
        results.append(res)
        if not res["ok"]:
            emit(
                "error",
                "unit unhealthy — rolling back",
                unit=name,
                detail=res["detail"],
            )
            rollback_unit(unit, rendered)
            failure = res["detail"]
            break
        emit(
            "info",
            "unit deployed dormant",
            unit=name,
            namespace=unit["namespace"],
            degraded=res.get("expectDegraded"),
        )

    summary = {
        "runbookId": RUNBOOK_ID,
        "execute": execute,
        "units": results,
        "result": (
            "FAIL" if failure or any(not r.get("ok") for r in results) else "PASS"
        ),
    }
    emit(
        "info" if summary["result"] == "PASS" else "error",
        "estate deploy wave complete",
        **summary,
    )
    if failure:
        raise RunbookError(f"wave halted fail-closed: {failure}")
    return 0 if summary["result"] == "PASS" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as exc:
        emit("error", "runbook failed closed", error=str(exc))
        raise SystemExit(2)

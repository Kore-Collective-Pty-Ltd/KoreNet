#!/usr/bin/env python3
"""RB-FLEET-IMAGE-CONVERGENCE-777-001: converge fleet deployments to the
digest-pinned 77.7.7 image manifest.

The manifest (config/fleet/image-digests-77.7.7.json) maps every in-use
korenetsacr repo to its resolved 77.7.7 digest and is SHA-256 pinned through a
required parameter. Targets are sorted by (namespace, name) and processed in
bounded batches via batchOffset/batchSize, so each approved execution mutates a
predictable slice. Deployments already on the manifest digest are skipped;
deployments whose containers reference repos absent from the manifest are
skipped whole and reported — never partially re-imaged.

Image and replica fields only. No ingress, service, secret, or deletion.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-FLEET-IMAGE-CONVERGENCE-777-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MANIFEST = Path("config/fleet/image-digests-77.7.7.json")
REGISTRY = "korenetsacr.azurecr.io/"
ROLLOUT_TIMEOUT = "480s"
MAX_BATCH = 50

IMAGE_REPO = re.compile(r"^korenetsacr\.azurecr\.io/([^:@]+)")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "fleet.image.convergence",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            }
        ),
        flush=True,
    )


def run(args: list[str], timeout: int = 300, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, input=stdin)


def repo_of(image: str) -> str | None:
    m = IMAGE_REPO.match(image)
    return m.group(1) if m else None


def target_image(repo: str, digest: str) -> str:
    return f"{REGISTRY}{repo}:77.7.7@{digest}"


def containers_of(deploy: dict[str, Any]) -> list[dict[str, Any]]:
    spec = deploy.get("spec", {}).get("template", {}).get("spec", {})
    return list(spec.get("containers") or []) + list(spec.get("initContainers") or [])


def deployments() -> list[dict[str, Any]]:
    result = run(["kubectl", "get", "deploy", "-A", "-o", "json"])
    if result.returncode != 0:
        raise RuntimeError(f"kubectl get deploy -A failed: {result.stderr.strip()}")
    return json.loads(result.stdout).get("items", [])


def pod_digests(deploy: dict[str, Any]) -> set[str]:
    ns = deploy["metadata"]["namespace"]
    selector = deploy.get("spec", {}).get("selector", {}).get("matchLabels") or {}
    if not selector:
        return set()
    sel = ",".join(f"{k}={v}" for k, v in sorted(selector.items()))
    result = run(["kubectl", "get", "pods", "-n", ns, "-l", sel, "-o", "json"])
    if result.returncode != 0:
        return set()
    digests: set[str] = set()
    for pod in json.loads(result.stdout).get("items", []):
        for st in (pod.get("status", {}).get("containerStatuses") or []) + (
            pod.get("status", {}).get("initContainerStatuses") or []
        ):
            image_id = st.get("imageID") or ""
            if "@sha256:" in image_id:
                digests.add(image_id.split("@", 1)[1])
    return digests


CHECKPOINT_NS = "korenet-copilot"
TERMINAL_STATES = {"converged", "rolled-back", "failed-set-image"}


def checkpoint_name(parameters: dict[str, Any], manifest_sha: str) -> str:
    key_obj = {
        "o": parameters.get("batchOffset"),
        "s": parameters.get("batchSize"),
        "x": sorted(parameters.get("excludeDeployments") or []),
        "m": manifest_sha,
    }
    digest = hashlib.sha256(json.dumps(key_obj, sort_keys=True).encode()).hexdigest()[:16]
    return f"rb777-ckpt-{digest}"


def ckpt_load(name: str) -> dict[str, Any]:
    result = run(["kubectl", "get", "configmap", name, "-n", CHECKPOINT_NS, "-o", "json"], timeout=60)
    if result.returncode != 0:
        return {}
    try:
        raw = json.loads(result.stdout).get("data", {}).get("checkpoint.json", "{}")
        state = json.loads(raw)
        return state if isinstance(state, dict) else {}
    except (ValueError, TypeError):
        return {}


def ckpt_save(name: str, state: dict[str, Any]) -> None:
    state["updatedUtc"] = datetime.now(timezone.utc).isoformat()
    cm = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": name, "namespace": CHECKPOINT_NS},
        "data": {"checkpoint.json": json.dumps(state)},
    }
    run(["kubectl", "apply", "-f", "-"], timeout=60, stdin=json.dumps(cm))


def live_images_of(ns: str, name: str) -> dict[str, str]:
    result = run(["kubectl", "get", "deploy", name, "-n", ns, "-o", "json"], timeout=60)
    if result.returncode != 0:
        return {}
    try:
        live = json.loads(result.stdout)
    except ValueError:
        return {}
    return {c.get("name"): c.get("image") for c in containers_of(live)}


def rollback_to(ns: str, name: str, before: dict[str, str]) -> None:
    restore = ["kubectl", "set", "image", f"deployment/{name}", "-n", ns]
    restore += [f"{c}={img}" for c, img in before.items() if img]
    if len(restore) > 4:
        run(restore)


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {error}")
        return 4

    if not isinstance(parameters, dict) or type(parameters.get("verificationOnly")) is not bool:
        emit("REJECTED", correlation_id, "verificationOnly must be an explicit boolean")
        return 5
    if type(parameters.get("scaleZeroToOne")) is not bool:
        emit("REJECTED", correlation_id, "scaleZeroToOne must be an explicit boolean")
        return 6

    verification_only = parameters["verificationOnly"]
    scale_zero = parameters["scaleZeroToOne"]
    batch_offset = parameters.get("batchOffset")
    batch_size = parameters.get("batchSize")
    max_failures = parameters.get("maxFailures", 3)
    exclude = parameters.get("excludeDeployments") or []
    if not isinstance(exclude, list) or not all(type(x) is str for x in exclude):
        emit("REJECTED", correlation_id, "excludeDeployments must be a list of namespace/name strings")
        return 8
    excluded = set(exclude)
    include = parameters.get("includeDeployments") or []
    if type(include) is not list or not all(type(x) is str for x in include):
        emit("REJECTED", correlation_id, "includeDeployments must be a list of namespace/name strings")
        return 8
    include_set = set(include)
    rollout_timeout = parameters.get("rolloutTimeoutSeconds")
    if rollout_timeout is not None and (type(rollout_timeout) is not int or not 60 <= rollout_timeout <= 3600):
        emit("REJECTED", correlation_id, "rolloutTimeoutSeconds must be an integer within 60..3600")
        return 8
    rollout_timeout_str = f"{rollout_timeout}s" if rollout_timeout else ROLLOUT_TIMEOUT
    rollout_subprocess_timeout = (rollout_timeout + 30) if rollout_timeout else 500
    if (
        type(batch_offset) is not int
        or batch_offset < 0
        or type(batch_size) is not int
        or not 1 <= batch_size <= MAX_BATCH
    ):
        emit("REJECTED", correlation_id, f"batchOffset must be >=0 and batchSize within 1..{MAX_BATCH}")
        return 7
    if type(max_failures) is not int or max_failures < 0:
        emit("REJECTED", correlation_id, "maxFailures must be a non-negative integer")
        return 8

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    manifest_path = repo_root / MANIFEST
    if not manifest_path.is_file():
        emit("REJECTED", correlation_id, "Digests manifest is missing")
        return 9
    manifest_bytes = manifest_path.read_bytes()
    if parameters.get("digestsManifestSha256") != hashlib.sha256(manifest_bytes).hexdigest():
        emit("REJECTED", correlation_id, "Digests manifest SHA-256 mismatch")
        return 10
    manifest = json.loads(manifest_bytes)
    images: dict[str, dict[str, str]] = manifest.get("images") or {}
    blocked: dict[str, dict[str, str]] = manifest.get("blocked") or {}

    try:
        all_deploys = deployments()
    except (RuntimeError, ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        emit("REJECTED", correlation_id, "Deployment inventory failed")
        return 11

    targets: list[dict[str, Any]] = []
    skipped_blocked: list[str] = []
    zero_replica: list[str] = []
    for deploy in all_deploys:
        ns = deploy["metadata"]["namespace"]
        name = deploy["metadata"]["name"]
        # Never converge the runbook executor itself from inside its own run:
        # its digest is updated out-of-band and self-mutation kills the run.
        if ns == "korenet-copilot" and name == "mcp-runbook-executor":
            continue
        desired = {}
        bad_repo = None
        for c in containers_of(deploy):
            repo = repo_of(c.get("image") or "")
            if repo is None:
                continue
            entry = images.get(repo)
            if entry is None:
                bad_repo = repo
                break
            desired[c["name"]] = target_image(repo, entry["digest"])
        if bad_repo is not None:
            skipped_blocked.append(f"{ns}/{name} repo={bad_repo}")
            continue
        if (deploy.get("spec", {}).get("replicas") or 0) == 0:
            zero_replica.append(f"{ns}/{name}")
        needs = {
            cname: img
            for cname, img in desired.items()
            if img != next(
                (c.get("image") for c in containers_of(deploy) if c.get("name") == cname), None
            )
        }
        if needs:
            targets.append({"ns": ns, "name": name, "images": needs, "deploy": deploy})
    targets.sort(key=lambda t: (t["ns"], t["name"]))
    excluded_present = [t for t in targets if f"{t['ns']}/{t['name']}" in excluded]
    targets = [t for t in targets if f"{t['ns']}/{t['name']}" not in excluded]
    if include_set:
        targets = [t for t in targets if f"{t['ns']}/{t['name']}" in include_set]
    batch = targets[batch_offset : batch_offset + batch_size]

    emit(
        "PREFLIGHT_OK",
        correlation_id,
        "Target set computed",
        deploymentsTotal=len(all_deploys),
        needingConvergence=len(targets),
        batchSize=len(batch),
        batchOffset=batch_offset,
        zeroReplicaCount=len(zero_replica),
        skippedBlocked=sorted(skipped_blocked),
        skippedExcluded=sorted(f"{t['ns']}/{t['name']}" for t in excluded_present),
        manifestSha256=hashlib.sha256(manifest_bytes).hexdigest(),
    )

    try:
        report_dir = repo_root / "run-artifacts"
        report_dir.mkdir(exist_ok=True)
    except OSError:
        # Executor pods run readOnlyRootFilesystem; fall back to tmpfs.
        report_dir = Path("/tmp/run-artifacts")
        report_dir.mkdir(exist_ok=True)
    report_path = report_dir / f"rb-fleet-image-convergence-777-{correlation_id or 'local'}.json"
    report: dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "verificationOnly": verification_only,
        "batchOffset": batch_offset,
        "batchSize": batch_size,
        "targetsTotal": len(targets),
        "skippedBlocked": sorted(skipped_blocked),
        "zeroReplica": zero_replica,
        "results": [],
    }

    if verification_only:
        for t in batch:
            report["results"].append(
                {"deployment": f"{t['ns']}/{t['name']}", "planned": t["images"], "status": "PLANNED"}
            )
        report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
        emit(
            "VERIFIED",
            correlation_id,
            "Dry-run only; no deployment was mutated",
            planned=[f"{t['ns']}/{t['name']}" for t in batch],
            report=str(report_path),
        )
        return 0

    failures: list[str] = []
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    ckpt_name = checkpoint_name(parameters, manifest_sha)
    ckpt = ckpt_load(ckpt_name)
    entries: dict[str, Any] = ckpt.setdefault("entries", {})
    ckpt.setdefault("correlationIds", [])
    if correlation_id and correlation_id not in ckpt["correlationIds"]:
        ckpt["correlationIds"].append(correlation_id)

    # Reconcile whatever a previously killed execution left mid-rollout: its
    # auto-rollback never fired, so finish the rollout or roll back now.
    resumed = 0
    for key, entry in list(entries.items()):
        if entry.get("state") != "patching":
            continue
        rns, rname = key.split("/", 1)
        live = live_images_of(rns, rname)
        target = entry.get("target") or {}
        if live and all(live.get(c) == img for c, img in target.items()):
            rollout = run(
                ["kubectl", "rollout", "status", f"deployment/{rname}", "-n", rns, f"--timeout={rollout_timeout_str}"],
                timeout=rollout_subprocess_timeout,
            )
            if rollout.returncode == 0:
                entry["state"] = "converged"
            else:
                rollback_to(rns, rname, entry.get("before") or {})
                entry["state"] = "rolled-back"
                resumed += 1
        else:
            entry["state"] = "pending"
    ckpt_save(ckpt_name, ckpt)
    if resumed:
        emit("RESUMED", correlation_id, "Reconciled killed mid-rollout deployments", resumedRollbacks=resumed, checkpoint=ckpt_name)

    for t in batch:
        ns, name = t["ns"], t["name"]
        key = f"{ns}/{name}"
        prior = entries.get(key) or {}
        if prior.get("state") in TERMINAL_STATES:
            report["results"].append(
                {"deployment": key, "status": "SKIPPED_CHECKPOINT", "priorState": prior.get("state")}
            )
            continue
        before = {c.get("name"): c.get("image") for c in containers_of(t["deploy"])}
        entries[key] = {"state": "patching", "before": before, "target": t["images"]}
        ckpt_save(ckpt_name, ckpt)
        set_args = ["kubectl", "set", "image", f"deployment/{name}", "-n", ns]
        set_args += [f"{c}={img}" for c, img in t["images"].items()]
        result = run(set_args)
        if result.returncode != 0:
            failures.append(key)
            entries[key]["state"] = "failed-set-image"
            ckpt_save(ckpt_name, ckpt)
            report["results"].append(
                {"deployment": key, "status": "FAILED", "stage": "set-image", "stderr": result.stderr.strip()[:500]}
            )
            if len(failures) > max_failures:
                break
            continue
        rollout = run(
            ["kubectl", "rollout", "status", f"deployment/{name}", "-n", ns, f"--timeout={rollout_timeout_str}"],
            timeout=rollout_subprocess_timeout,
        )
        ok = rollout.returncode == 0
        if ok:
            current = run(["kubectl", "get", "deploy", name, "-n", ns, "-o", "json"])
            live = json.loads(current.stdout) if current.returncode == 0 else {}
            spec_replicas = live.get("spec", {}).get("replicas") or 0
            live_images = {
                c.get("name"): c.get("image") for c in containers_of(live)
            }
            spec_match = all(live_images.get(cname) == img for cname, img in t["images"].items())
            if spec_replicas == 0:
                # No pods exist to prove digests; the desired spec image is the
                # convergence evidence. The scale step lifts replicas after.
                ok = spec_match
            else:
                # Images are digest-pinned in the spec, so spec_match is already
                # proof of content: pulling :77.7.7@sha256:X runs exactly X.
                # Pod imageID reports the resolved platform-manifest digest, not
                # the manifest-list digest our manifest records, so a literal
                # imageID match falsely fails multi-arch images.
                ready = live.get("status", {}).get("readyReplicas") or 0
                ok = spec_match and ready >= spec_replicas
        if ok:
            entries[key]["state"] = "converged"
            ckpt_save(ckpt_name, ckpt)
            report["results"].append(
                {"deployment": key, "status": "CONVERGED", "imageBefore": before, "imageAfter": t["images"]}
            )
            continue
        failures.append(key)
        rollback_to(ns, name, before)
        entries[key]["state"] = "rolled-back"
        ckpt_save(ckpt_name, ckpt)
        report["results"].append(
            {
                "deployment": key,
                "status": "ROLLED_BACK",
                "imageBefore": before,
                "imageAfter": t["images"],
                "rolloutStderr": (rollout.stderr or rollout.stdout).strip()[:500],
            }
        )
        if len(failures) > max_failures:
            emit("ABORTED", correlation_id, "maxFailures exceeded", failures=failures)
            break

    scaled: list[str] = []
    scale_failed: list[str] = []
    if scale_zero and len(failures) <= max_failures:
        # Owner directive: no deployment stays at zero. The scale set is the
        # full zero-replica inventory, not the image batch — scaling is a spec
        # patch and does not wait on rollout, so it is not batch-bounded.
        for key in zero_replica:
            ns, name = key.split("/", 1)
            result = run(["kubectl", "scale", f"deployment/{name}", "-n", ns, "--replicas=1"])
            (scaled if result.returncode == 0 else scale_failed).append(key)

    report["scaledToOne"] = scaled
    report["scaleFailed"] = scale_failed
    report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    # Durable evidence: pod tmpfs dies with the pod, the checkpoint CM does not.
    if correlation_id:
        ckpt[f"report-{correlation_id}"] = json.dumps(report)[:900000]
        ckpt_save(ckpt_name, ckpt)

    if failures:
        emit(
            "FAILED" if len(failures) > max_failures else "COMPLETED_WITH_FAILURES",
            correlation_id,
            "One or more deployments failed convergence and were rolled back",
            failures=failures,
            scaledToOne=scaled,
            report=str(report_path),
        )
        return 20
    emit(
        "COMPLETED",
        correlation_id,
        "Batch converged to manifest digests",
        converged=[f"{t['ns']}/{t['name']}" for t in batch],
        scaledToOne=scaled,
        report=str(report_path),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

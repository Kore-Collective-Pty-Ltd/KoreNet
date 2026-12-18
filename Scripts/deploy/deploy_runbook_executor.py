#!/usr/bin/env python3
"""Canonical governed deployer for mcp/runbook-executor.

Single-writer deployment guard — prevents the observed failure mode where two
pipelines raced `deployment/mcp-runbook-executor`, one applying a truncated
digest (InvalidImageName) mid-rollout and restarting it repeatedly.

Guards applied, in order:
  1. Image reference validation. `@sha256:` digests must be full 64-hex;
     `:tag` references are resolved to their ACR manifest digest and pinned
     (the deployment never receives a mutable tag).
  2. ACR existence proof for the resolved digest.
  3. A coordination.k8s.io/v1 Lease (`runbook-executor-deploy-lock`) — one
     writer at a time; a stale/expired lease is reclaimable, a live one blocks.
  4. Atomic pod-template patch (image + env in ONE generation bump) so a
     second writer cannot split a rollout into two competing generations.
  5. Rollout watch with bounded timeout; lease is always released.

Stdlib + kubectl/az only. Emits JSONL events to stdout for the durable chain.
"""
import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

LEASE_NAME = "runbook-executor-deploy-lock"
LEASE_SECONDS = 600
ACQUIRE_BUDGET_S = 900
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
LOCK_ANNOTATION = "deploy.korenet/lock-holder"


def emit(event: str, **fields) -> None:
    print(json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(),
        "source": "deploy-runbook-executor",
        "event": event,
        **fields,
    }, default=str), flush=True)


def run(cmd: list[str], check: bool = True, capture: bool = True):
    exe = shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], check=check,
                          capture_output=capture, text=True)


def kubectl_json(*args):
    res = run(["kubectl", *args, "-o", "json"])
    return json.loads(res.stdout)


def resolve_image(image: str, registry: str) -> str:
    """Return a digest-pinned reference; reject anything we cannot prove."""
    if "@" in image:
        ref, digest = image.rsplit("@", 1)
        if not DIGEST_RE.match(digest):
            raise SystemExit(
                f"REFUSE: digest '{digest}' is not full sha256:<64-hex> "
                f"(truncated digests produce InvalidImageName rollouts)"
            )
        _assert_acr_digest(ref, digest, registry)
        if ".azurecr.io/" not in ref:
            ref = f"{registry}.azurecr.io/{ref}"
        return f"{ref}@{digest}"
    if ":" not in image:
        raise SystemExit("REFUSE: pass name:tag or name@sha256:<64-hex>")
    ref, tag = image.rsplit(":", 1)
    if tag == "latest":
        raise SystemExit("REFUSE: 'latest' is not deployable — pass an immutable tag")
    repo = ref.split(".azurecr.io/")[-1]
    digest = _acr_digest_for_tag(repo, tag, registry)
    if ".azurecr.io/" not in ref:
        ref = f"{registry}.azurecr.io/{ref}"
    return f"{ref}@{digest}"


def _acr_digest_for_tag(repo: str, tag: str, registry: str) -> str:
    res = run(["az", "acr", "manifest", "show-metadata", "--registry", registry,
               "--name", f"{repo}:{tag}", "--query", "digest", "-o", "tsv"],
              check=False)
    digest = res.stdout.strip()
    if res.returncode != 0 or not DIGEST_RE.match(digest):
        raise SystemExit(f"REFUSE: no ACR manifest for {repo}:{tag} in {registry}")
    return digest


def _assert_acr_digest(repo: str, digest: str, registry: str) -> None:
    repo = repo.split(".azurecr.io/")[-1]
    res = run(["az", "acr", "manifest", "show-metadata", "--registry", registry,
               "--name", f"{repo}@{digest}", "--query", "digest", "-o", "tsv"],
              check=False)
    if res.returncode != 0 or res.stdout.strip() != digest:
        raise SystemExit(f"REFUSE: digest {digest[:19]}… not found in {registry}/{repo}")


def pipe(cmd: list[str], stdin_text: str):
    exe = shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], input=stdin_text,
                          capture_output=True, text=True)


def acquire_lease(ns: str, holder: str) -> dict:
    deadline = time.time() + ACQUIRE_BUDGET_S
    while True:
        res = run(["kubectl", "-n", ns, "get", "lease", LEASE_NAME,
                   "-o", "json"], check=False)
        if res.returncode != 0:
            body = {
                "apiVersion": "coordination.k8s.io/v1", "kind": "Lease",
                "metadata": {"name": LEASE_NAME, "namespace": ns},
                "spec": {"holderIdentity": holder,
                         "leaseDurationSeconds": LEASE_SECONDS,
                         "renewTime": datetime.now(timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%S.%fZ")},
            }
            c = pipe(["kubectl", "-n", ns, "create", "-f", "-"],
                     json.dumps(body))
            if c.returncode == 0:
                emit("lease.acquired", holder=holder, lease=LEASE_NAME)
                return body
            if "AlreadyExists" not in c.stderr:
                raise SystemExit(f"REFUSE: lease create failed: {c.stderr.strip()}")
            continue
        lease = json.loads(res.stdout)
        spec = lease.get("spec", {})
        current = spec.get("holderIdentity", "")
        renew = _parse_ts(spec.get("renewTime") or spec.get("acquireTime"))
        duration = int(spec.get("leaseDurationSeconds") or LEASE_SECONDS)
        alive = renew and (time.time() - renew) < duration
        if alive and current != holder:
            emit("lease.held", holder=current, renewAge=int(time.time() - renew))
            if time.time() > deadline:
                raise SystemExit(
                    f"REFUSE: lease held by '{current}' (renewed "
                    f"{int(time.time() - renew)}s ago) — deploy lock is live")
            time.sleep(15)
            continue
        # expired or ours: claim via resourceVersion-checked replace
        lease["spec"] = {**spec, "holderIdentity": holder,
                         "leaseDurationSeconds": LEASE_SECONDS,
                         "renewTime": datetime.now(timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%S.%fZ")}
        rep = pipe(["kubectl", "-n", ns, "replace", "-f", "-"],
                   json.dumps(lease))
        if rep.returncode == 0:
            emit("lease.acquired", holder=holder, lease=LEASE_NAME,
                 previousHolder=current or None)
            return lease
        if "Conflict" in rep.stderr:
            continue
        raise SystemExit(f"REFUSE: lease replace failed: {rep.stderr.strip()}")


def release_lease(ns: str, holder: str) -> None:
    res = run(["kubectl", "-n", ns, "delete", "lease", LEASE_NAME], check=False)
    emit("lease.released", holder=holder, ok=res.returncode == 0)


def current_username() -> str:
    """The caller's authenticated Kubernetes username — what the admission
    webhook sees as userInfo.username. Falls back to the OS identity."""
    res = run(["kubectl", "auth", "whoami", "-o", "json"], check=False)
    if res.returncode == 0:
        try:
            user = json.loads(res.stdout)["status"]["userInfo"]["username"]
            if user:
                return user
        except (KeyError, json.JSONDecodeError):
            pass
    return getpass.getuser() or "unknown"


def default_holder() -> str:
    # username:session — two writers sharing one kube identity still get
    # distinct holder identities, so the lease arbitrates between them.
    return f"{current_username()}:{uuid.uuid4().hex[:8]}"


def _parse_ts(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ") \
            .replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None


def apply_image_and_env(ns: str, deployment: str, image: str, env: dict[str, str],
                        container: str, holder: str,
                        env_secret: dict[str, tuple[str, str]] | None = None,
                        drain_grace: int | None = None) -> None:
    deploy = kubectl_json("-n", ns, "get", "deployment", deployment)
    pod_spec = deploy["spec"]["template"]["spec"]
    containers = pod_spec["containers"]
    target = next((c for c in containers if c["name"] == container), None)
    if target is None:
        raise SystemExit(f"REFUSE: container '{container}' not in {deployment}")
    old_image = target.get("image")
    target["image"] = image
    if drain_grace is not None:
        # Runbook dispatches block the event loop up to ~30 min; the executor
        # drains the in-flight dispatch on SIGTERM, so deletion must wait.
        # Liveness is pointed at the off-loop sentinel so a busy executor is
        # only killed when it exceeds its declared budget.
        pod_spec["terminationGracePeriodSeconds"] = drain_grace
        target["livenessProbe"] = {
            "httpGet": {"path": "/healthz", "port": "liveness"},
            # Explicit nulls clear any handler the live spec carries, so the
            # merged probe never holds more than one handler type.
            "tcpSocket": None,
            "exec": None,
            "grpc": None,
            "initialDelaySeconds": 15,
            "periodSeconds": 20,
            "failureThreshold": 3,
        }
        ports = {p.get("name"): p for p in target.get("ports", [])}
        ports.setdefault("liveness", {
            "name": "liveness", "containerPort": 8081, "protocol": "TCP",
        })
        target["ports"] = list(ports.values())
    existing = {e["name"]: e for e in target.get("env", [])}
    for k, v in env.items():
        existing[k] = {"name": k, "value": v}
    for k, (secret_name, secret_key) in (env_secret or {}).items():
        existing[k] = {
            "name": k,
            "valueFrom": {
                "secretKeyRef": {"name": secret_name, "key": secret_key}
            },
        }
    if env or env_secret:
        target["env"] = list(existing.values())
    # The lock-holder annotation rides the same atomic patch — the
    # executor-deploy-guard webhook admits the write only when it equals the
    # live Lease holderIdentity.
    patch_pod_spec: dict = {"containers": [target]}
    if drain_grace is not None:
        patch_pod_spec["terminationGracePeriodSeconds"] = drain_grace
    patch = {
        "metadata": {"annotations": {LOCK_ANNOTATION: holder}},
        "spec": {"template": {"spec": patch_pod_spec}},
    }
    res = run(["kubectl", "-n", ns, "patch", "deployment", deployment,
               "--type", "strategic", "-p", json.dumps(patch)], check=False)
    if res.returncode != 0:
        raise SystemExit(f"REFUSE: patch failed: {res.stderr.strip()}")
    emit("deployment.patched", fromImage=old_image, toImage=image,
         envKeys=sorted(env), lockHolder=holder)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--image", required=True,
                    help="repo:tag or repo@sha256:<64-hex> (resolved+pinned)")
    ap.add_argument("--namespace", default="korenet-copilot")
    ap.add_argument("--deployment", default="mcp-runbook-executor")
    ap.add_argument("--container", default="mcp-runbook-executor")
    ap.add_argument("--registry", default="korenetsacr")
    ap.add_argument("--env", action="append", default=[],
                    help="KEY=VALUE applied with the image in one patch")
    ap.add_argument("--env-secret", action="append", default=[],
                    metavar="KEY=SECRET:SECRETKEY",
                    help="env var sourced from a secretKeyRef (value never "
                         "touches the command line)")
    ap.add_argument("--holder", default=None,
                    help="lease holderIdentity — defaults to "
                         "<k8s username>:<session> for the admission webhook")
    ap.add_argument("--drain-grace", type=int, default=None,
                    help="terminationGracePeriodSeconds for in-flight "
                         "dispatch drain; also repoints livenessProbe at the "
                         "off-event-loop sentinel port")
    ap.add_argument("--rollout-timeout", type=int, default=600)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    env = dict(e.split("=", 1) for e in args.env)
    env_secret: dict[str, tuple[str, str]] = {}
    for spec in args.env_secret:
        key, _, ref = spec.partition("=")
        secret_name, sep, secret_key = ref.partition(":")
        if not key or not sep or not secret_name or not secret_key:
            raise SystemExit(
                f"REFUSE: --env-secret must be KEY=SECRET:SECRETKEY, got {spec!r}"
            )
        env_secret[key] = (secret_name, secret_key)
    pinned = resolve_image(args.image, args.registry)
    emit("image.resolved", requested=args.image, pinned=pinned)
    if args.dry_run:
        emit("dry-run.complete", pinned=pinned, env=env,
             envSecretKeys=sorted(env_secret))
        return 0

    holder = (args.holder or os.environ.get("DEPLOY_HOLDER")
              or os.environ.get("BUILD_BUILDID") or default_holder())
    acquire_lease(args.namespace, holder)
    try:
        apply_image_and_env(args.namespace, args.deployment, pinned, env,
                            args.container, holder, env_secret,
                            drain_grace=args.drain_grace)
        res = run(["kubectl", "-n", args.namespace, "rollout", "status",
                   f"deployment/{args.deployment}",
                   f"--timeout={args.rollout_timeout}s"], check=False)
        ok = res.returncode == 0
        emit("rollout.complete" if ok else "rollout.failed",
             detail=(res.stdout or res.stderr).strip().splitlines()[-1:])
        return 0 if ok else 2
    finally:
        release_lease(args.namespace, holder)


if __name__ == "__main__":
    sys.exit(main())

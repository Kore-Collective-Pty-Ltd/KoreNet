#!/usr/bin/env python3
"""RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1 executor script.

Idempotent, fail-closed repair/resync of broken Kubernetes workloads
(CrashLoopBackOff / ImagePullBackOff / CreateContainerConfigError) in the
KoreNet cluster.

HARD SAFETY BOUNDARY
====================
This runbook is INFRASTRUCTURE ONLY. It MUST NOT, under any circumstances:
  * post to a ledger / general ledger / nostro / treasury,
  * force, refresh, approve, reverse, or mark a payment or settlement,
  * mutate customer-visible balances or settlement visibility,
  * generate any bank-issued / settlement-proof artifact.

Any workload whose name matches the PAYMENT_GUARD denylist is refused — the
script will not patch, restart, scale, or re-image it. Repairs are limited to
re-pinning known-good image tags, restoring required non-secret env vars, and
restarting rollouts.

Dry-run is the default. Nothing is changed unless --execute is passed.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Safety guard: workloads this runbook is NEVER allowed to touch.
# ---------------------------------------------------------------------------
PAYMENT_GUARD = re.compile(
    r"(payment|settle|settlement|ledger|nostro|treasury|gl-post|posting|"
    r"credit|disburse|payout|swift|pacs|mt103|recon-credit|godmode|omega|gfo)",
    re.IGNORECASE,
)

# Broken-state container states this runbook repairs.
BROKEN_STATES = (
    "CrashLoopBackOff",
    "ImagePullBackOff",
    "ErrImagePull",
    "CreateContainerConfigError",
)


@dataclass
class RepairAction:
    """A single declared repair for one deployment."""

    namespace: str
    deployment: str
    # Optional: re-pin container image to a known-good tag {container: image}.
    set_images: dict[str, str] = field(default_factory=dict)
    # Optional: ensure required non-secret env vars present {container: {k: v}}.
    ensure_env: dict[str, dict[str, str]] = field(default_factory=dict)
    # Always safe: restart the rollout to pick up config/secret changes.
    restart: bool = True
    reason: str = ""


def guarded(name: str) -> bool:
    """True if the workload name is on the payment/settlement denylist."""
    return bool(PAYMENT_GUARD.search(name))


def kubectl(args: list[str], execute: bool) -> tuple[int, str]:
    """Run kubectl. Read-only verbs always run; mutating verbs only with execute."""
    mutating = bool({"set", "patch", "rollout", "scale", "apply", "create", "delete"} & set(args))
    if mutating and not execute:
        print(f"  [dry-run] would run: kubectl {' '.join(args)}")
        return 0, "dry-run"
    try:
        proc = subprocess.run(
            ["kubectl", *args],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except FileNotFoundError:
        return 127, "kubectl not found on PATH"
    except subprocess.TimeoutExpired:
        return 124, "kubectl timed out"


def discover_broken(namespace: str) -> list[str]:
    """Return names of pods in a broken state (read-only)."""
    rc, out = kubectl(["get", "pods", "-n", namespace, "--no-headers"], execute=True)
    if rc != 0:
        print(f"  could not list pods in {namespace}: {out}")
        return []
    broken: list[str] = []
    for line in out.splitlines():
        if any(s in line for s in BROKEN_STATES):
            broken.append(line.split()[0])
    return broken


def apply_action(action: RepairAction, execute: bool) -> dict:
    """Apply one RepairAction, honouring the payment guard and dry-run flag."""
    target = f"{action.namespace}/{action.deployment}"
    result: dict = {"target": target, "reason": action.reason, "steps": []}

    if guarded(action.deployment):
        result["status"] = "REFUSED"
        result["detail"] = "payment/settlement/ledger guard — runbook will not touch this workload"
        print(f"  REFUSED {target}: {result['detail']}")
        return result

    for container, image in action.set_images.items():
        if guarded(image):
            result["steps"].append({"set-image": container, "status": "REFUSED-image-name"})
            continue
        rc, out = kubectl(
            ["set", "image", "-n", action.namespace,
             f"deployment/{action.deployment}", f"{container}={image}"],
            execute,
        )
        result["steps"].append({"set-image": f"{container}={image}", "rc": rc, "out": out[:200]})

    for container, kv in action.ensure_env.items():
        for key, val in kv.items():
            rc, out = kubectl(
                ["set", "env", "-n", action.namespace,
                 f"deployment/{action.deployment}", f"{key}={val}", "-c", container],
                execute,
            )
            result["steps"].append({"set-env": key, "rc": rc, "out": out[:200]})

    if action.restart:
        rc, out = kubectl(
            ["rollout", "restart", "-n", action.namespace, f"deployment/{action.deployment}"],
            execute,
        )
        result["steps"].append({"rollout-restart": True, "rc": rc, "out": out[:200]})

    result["status"] = "APPLIED" if execute else "DRY-RUN"
    return result


def load_plan(path: str | None) -> list[RepairAction]:
    """Load repair actions from a JSON plan file, or return an empty plan."""
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    actions = []
    for item in raw.get("actions", []):
        actions.append(
            RepairAction(
                namespace=item["namespace"],
                deployment=item["deployment"],
                set_images=item.get("set_images", {}),
                ensure_env=item.get("ensure_env", {}),
                restart=item.get("restart", True),
                reason=item.get("reason", ""),
            )
        )
    return actions


def main() -> int:
    ap = argparse.ArgumentParser(description="Cluster workload repair/resync (infra only).")
    ap.add_argument("--namespace", default="default", help="namespace to scan for broken pods")
    ap.add_argument("--plan", help="JSON plan of RepairActions to apply")
    ap.add_argument("--confirm", help="exact confirmation phrase (required with --execute)")
    ap.add_argument("--execute", action="store_true", help="apply changes (default: dry-run)")
    args = ap.parse_args()

    runbook_id = "RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1"
    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"

    print(f"== {runbook_id} ==")
    print(f"mode: {'EXECUTE' if args.execute else 'DRY-RUN'}  namespace: {args.namespace}")

    if args.execute and args.confirm != expected_phrase:
        print("FAIL-CLOSED: --execute requires the exact confirmation phrase:")
        print(f'  --confirm "{expected_phrase}"')
        return 2

    print("\n-- discovering broken workloads (read-only) --")
    broken = discover_broken(args.namespace)
    if broken:
        for name in broken:
            flag = "  (GUARDED — will not be touched)" if guarded(name) else ""
            print(f"  broken: {name}{flag}")
    else:
        print("  none found")

    actions = load_plan(args.plan)
    if not actions:
        print("\nNo repair plan supplied (--plan). Discovery-only run complete.")
        print("Provide a JSON plan with explicit set_images / ensure_env to repair.")
        return 0

    print(f"\n-- applying {len(actions)} repair action(s) --")
    results = [apply_action(a, args.execute) for a in actions]

    summary = {
        "runbookId": runbook_id,
        "mode": "EXECUTE" if args.execute else "DRY-RUN",
        "namespace": args.namespace,
        "brokenDiscovered": broken,
        "results": results,
    }
    print("\n== summary ==")
    print(json.dumps(summary, indent=2))
    refused = [r for r in results if r.get("status") == "REFUSED"]
    if refused:
        print(f"\n{len(refused)} action(s) REFUSED by payment/settlement guard.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

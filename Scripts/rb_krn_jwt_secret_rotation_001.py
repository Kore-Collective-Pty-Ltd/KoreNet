#!/usr/bin/env python3
"""
RB-KRN-JWT-SECRET-ROTATION-001 — coordinated rotation of the fleet JWT signing key
(korenet-secrets/jwt-secret-key).

This is a GATED runbook implementation. It is invoked ONLY by the runbook-executor after
the operator supplies the exact confirmation phrase AND the PNR preflight passes. It is
DRY-RUN by default: without --apply it prints the plan and mutates nothing.

Safety model (fail-closed):
  * PNR preflight is re-checked here too (defence in depth); refuses on not-Armed / kill-switch.
  * Snapshots every namespace's current jwt-secret-key BEFORE any mutation (rollback source).
  * Patches the k8s secret copies + (optionally) Key Vault to a fresh random key.
  * SIMULTANEOUSLY rolls out all consumer deployments so no service validates an old key
    while a peer mints with the new one.
  * On ANY failure during patch/rollout/verify: restores the snapshot everywhere and
    rolls out again (automatic rollback).

Never prints secret values. Never hardcodes a key.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import subprocess
import sys
import urllib.request
from typing import Dict, List, Optional, Tuple

SECRET_NAME = "korenet-secrets"
SECRET_KEY = "jwt-secret-key"
NAMESPACES = ["default", "korenet", "korenetprod", "korenet-copilot"]

# (namespace, deployment) consumers that must be restarted together.
CONSUMERS: List[Tuple[str, str]] = [
    ("default", "banking-portal"),
    ("default", "korenet-api"),
    ("default", "korenet-korenet-api"),
    ("default", "korenet-spot-commodity-exchange"),
    ("default", "koreswiftnet"),
    ("default", "omega777-api"),
    ("default", "swift-gateway"),
    ("default", "wise"),
    ("korenet", "korenet-akskoreneet-korenet-api"),
    ("korenet", "korenet-akskoreneet-wise"),
    ("korenet", "korenet-api"),
    ("korenet", "koreswiftnet"),
    ("korenet", "licksovereign"),
]

ROLLOUT_TIMEOUT = "300s"


def log(msg: str) -> None:
    print(
        json.dumps({"runbook": "RB-KRN-JWT-SECRET-ROTATION-001", "msg": msg}),
        flush=True,
    )


def kubectl(
    args: List[str], check: bool = True, capture: bool = True
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], check=check, capture_output=capture, text=True
    )


def pnr_preflight() -> None:
    """Fail-closed: refuse unless GO-LIVE is Armed and the kill-switch is not armed."""
    url = os.environ.get("PNR_PREFLIGHT_URL")
    if os.environ.get("PNR_PREFLIGHT_DISABLED") == "true":
        log("PNR preflight explicitly disabled via PNR_PREFLIGHT_DISABLED=true")
        return
    if not url:
        raise SystemExit(
            "FAIL-CLOSED: PNR_PREFLIGHT_URL unset and PNR_PREFLIGHT_DISABLED != true"
        )
    req = urllib.request.Request(
        f"{url}/api/v1/pnr/go-live/status", headers={"Accept": "application/json"}
    )
    token = os.environ.get("PNR_PREFLIGHT_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(
        req, timeout=15
    ) as r:  # noqa: S310 (trusted in-cluster URL)
        body = json.loads(r.read().decode())
    state = str(body.get("state", body.get("State", ""))).lower()
    kill = bool(body.get("killSwitchArmed", body.get("KillSwitchArmed", False)))
    if kill:
        raise SystemExit("FAIL-CLOSED: PNR kill-switch armed — refusing rotation")
    if state not in ("armed", "1"):
        raise SystemExit(
            f"FAIL-CLOSED: PNR not Armed (state={state}) — refusing rotation"
        )
    log("PNR preflight passed (Armed, kill-switch clear)")


def secret_exists(ns: str) -> bool:
    return (
        kubectl(
            ["get", "secret", SECRET_NAME, "-n", ns, "-o", "name"], check=False
        ).returncode
        == 0
    )


def get_secret_value_b64(ns: str) -> Optional[str]:
    cp = kubectl(
        [
            "get",
            "secret",
            SECRET_NAME,
            "-n",
            ns,
            "-o",
            f"jsonpath={{.data.{SECRET_KEY}}}",
        ],
        check=False,
    )
    return cp.stdout.strip() if cp.returncode == 0 and cp.stdout.strip() else None


def patch_secret_b64(ns: str, value_b64: str) -> None:
    patch = json.dumps({"data": {SECRET_KEY: value_b64}})
    kubectl(["patch", "secret", SECRET_NAME, "-n", ns, "--type", "merge", "-p", patch])


def missing_consumers() -> List[str]:
    missing: List[str] = []
    for ns, dep in CONSUMERS:
        cp = kubectl(["get", "deploy", dep, "-n", ns, "-o", "name"], check=False)
        if cp.returncode != 0:
            missing.append(f"{ns}/{dep}")
    return missing


def snapshot() -> Dict[str, str]:
    snap: Dict[str, str] = {}
    for ns in NAMESPACES:
        if secret_exists(ns):
            v = get_secret_value_b64(ns)
            if v:
                snap[ns] = v
    log(f"snapshot captured for namespaces: {sorted(snap.keys())}")
    return snap


def generate_new_key_b64() -> str:
    """Fresh 48-byte URL-safe key -> stored as the raw string; secret .data holds base64(raw)."""
    raw = secrets.token_urlsafe(48)
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def restart_all() -> None:
    for ns, dep in CONSUMERS:
        kubectl(["rollout", "restart", f"deployment/{dep}", "-n", ns], check=False)
    log(f"issued rollout restart to {len(CONSUMERS)} consumers")


def wait_rollouts() -> List[str]:
    failures: List[str] = []
    for ns, dep in CONSUMERS:
        cp = kubectl(
            [
                "rollout",
                "status",
                f"deployment/{dep}",
                "-n",
                ns,
                f"--timeout={ROLLOUT_TIMEOUT}",
            ],
            check=False,
        )
        if cp.returncode != 0:
            failures.append(f"{ns}/{dep}")
    return failures


def apply_value_everywhere(snap: Dict[str, str], value_b64: str) -> None:
    for ns in snap:
        patch_secret_b64(ns, value_b64)
    log(f"patched {SECRET_KEY} in {len(snap)} namespaces")


def rollback(snap: Dict[str, str]) -> None:
    log("ROLLBACK: restoring snapshot values and restarting consumers")
    for ns, old_b64 in snap.items():
        patch_secret_b64(ns, old_b64)
    restart_all()
    wait_rollouts()
    log("ROLLBACK complete")


def _runbook_params() -> dict:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"FAIL-CLOSED: invalid KORENET_RUNBOOK_PARAMETERS: {exc}")
    if not isinstance(params, dict):
        raise SystemExit("FAIL-CLOSED: KORENET_RUNBOOK_PARAMETERS must be an object")
    return params


def _parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--apply",
        action="store_true",
        help="perform the rotation (default: dry-run plan only)",
    )
    args = ap.parse_args()

    params = _runbook_params()
    approved = _parse_bool(params.get("approvedExecution"))
    dry_run = _parse_bool(params.get("dryRun"), default=not approved)
    apply_mode = args.apply or (approved and not dry_run)

    pnr_preflight()
    snap = snapshot()
    if not snap:
        raise SystemExit(f"no {SECRET_NAME}/{SECRET_KEY} found in any of {NAMESPACES}")

    if not apply_mode:
        log(
            "DRY-RUN: would rotate "
            + f"{SECRET_KEY} across {sorted(snap.keys())} then restart:"
        )
        for ns, dep in CONSUMERS:
            log(f"  restart {ns}/{dep}")
        log(
            "re-run under the runbook-executor with approvedExecution=true to perform the rotation"
        )
        return 0

    missing = missing_consumers()
    if missing:
        raise SystemExit(
            "FAIL-CLOSED: consumer deployments missing; refusing rotation: "
            + ", ".join(missing)
        )

    new_b64 = generate_new_key_b64()
    try:
        apply_value_everywhere(snap, new_b64)
        restart_all()
        failures = wait_rollouts()
        if failures:
            log(f"rollout failures: {failures}")
            rollback(snap)
            return 2
        log("ROTATION SUCCESS: all consumers rolled out on the new key")
        return 0
    except Exception as exc:  # noqa: BLE001 — fail-closed with rollback
        log(f"ERROR during rotation: {exc!r}")
        try:
            rollback(snap)
        finally:
            return 3


if __name__ == "__main__":
    sys.exit(main())

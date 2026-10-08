#!/usr/bin/env python3
"""RB-RAIL-READINESS-CHECK-001 — verify each sender rail can actually carry
the batch before (re)dispatching.

Runs the in-pod readiness probe on the bank-agent egress of each rail:
  - bank-iveszajj/investec-agent-node     (akskorenet-banks SAN)
  - bank-sbzazajj/standardbank-agent-node (akskorenet-banks SAN)
  - bank-citius33/citibank-ny-agent-node  (akskorenet-banks eastus)

Prereq: the bundle + runner + korenet_infrastructure staging must already be
in the pods (done by the RB-ZAR-BATCH-RAIL-DISPATCH-001 flow). This script
re-pushes the current bundle and runs the probe. Prints PASS/FAIL per rail.
Usage: python Scripts/rb_rail_readiness_check_001.py
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STAGING = REPO / "staging"
BUNDLES = Path("C:/tmp/raildispatch")

PODS = {
    "iveszajj": (
        "aks-korenet-banks-southafricanorth",
        "bank-iveszajj",
        "deploy/investec-agent-node",
    ),
    "sbzazajj": (
        "aks-korenet-banks-southafricanorth",
        "bank-sbzazajj",
        "deploy/standardbank-agent-node",
    ),
    "citius33": (
        "aks-korenet-banks-eastus",
        "bank-citius33",
        "deploy/citibank-ny-agent-node",
    ),
}


def _sh(args, stdin_file=None):
    with open(stdin_file, "rb") if stdin_file else open(os.devnull, "rb") as f:
        return subprocess.run(
            args, stdin=f, capture_output=True, text=True, timeout=180
        )


import os  # noqa: E402


def push(ctx, ns, res, local, remote):
    _sh(
        [
            "kubectl",
            "--context",
            ctx,
            "-n",
            ns,
            "exec",
            "-i",
            res,
            "--",
            "sh",
            "-c",
            f"cat > {remote}",
        ],
        stdin_file=local,
    )


def main() -> int:
    results = {}
    for rail, (ctx, ns, res) in PODS.items():
        bundle = BUNDLES / f"bundle_{rail}.json"
        if not bundle.exists():
            results[rail] = {"ready": False, "error": "bundle missing"}
            continue
        try:
            push(
                ctx,
                ns,
                res,
                str(STAGING / "inpod_rail_check.py"),
                "/tmp/inpod_rail_check.py",
            )
            push(ctx, ns, res, str(bundle), "/tmp/dispatch_bundle.json")
            r = _sh(
                [
                    "kubectl",
                    "--context",
                    ctx,
                    "-n",
                    ns,
                    "exec",
                    res,
                    "--",
                    "python",
                    "/tmp/inpod_rail_check.py",
                ]
            )
            line = next(
                (l for l in r.stdout.splitlines() if l.startswith("CHECK_JSON")), ""
            )
            results[rail] = (
                json.loads(line.replace("CHECK_JSON ", "", 1))
                if line
                else {"ready": False, "error": r.stderr[:200]}
            )
        except Exception as exc:
            results[rail] = {"ready": False, "error": str(exc)[:200]}
        state = "READY" if results[rail].get("ready") else "NOT-READY"
        print(
            f"{rail:12} {state} "
            + "; ".join(
                f"{c['name']}={'ok' if c['ok'] else 'FAIL'}"
                for c in results[rail].get("checks", [])
            )
        )
    print(json.dumps(results, indent=1))
    return 0 if all(r.get("ready") for r in results.values()) else 2


if __name__ == "__main__":
    sys.exit(main())

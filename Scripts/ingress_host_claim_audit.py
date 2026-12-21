#!/usr/bin/env python3
"""Audit *.korenet.cloud ingress hostname ownership for contested claims (G-P1-006).

Read-only: shells out to ``kubectl get ingress -A -o json`` and reports every
hostname claimed by more than one Ingress, plus any wildcard ingresses.
nginx-ingress awards a duplicated host to a single claimant (effectively the
oldest server block wins) and silently ignores the rest, so duplicates are a
correctness hazard: chart changes to the losing claimant do nothing.

Usage:
    python Scripts/ingress_host_claim_audit.py                 # human report
    python Scripts/ingress_host_claim_audit.py --json out.json # machine report
    python Scripts/ingress_host_claim_audit.py --fail-on-contested  # CI gate

Exit codes: 0 = clean (or report-only), 1 = contested hosts found with
--fail-on-contested, 2 = kubectl/audit failure. This script NEVER mutates the
cluster; resolving contested ownership is an owner-gated decision.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path


def fetch_ingresses() -> list[dict]:
    proc = subprocess.run(
        ["kubectl", "get", "ingress", "-A", "-o", "json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        print(f"kubectl get ingress failed: {proc.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    return json.loads(proc.stdout)["items"]


def backend_services(rule: dict) -> list[str]:
    svcs = []
    for path in (rule.get("http") or {}).get("paths", []):
        svc = (path.get("backend") or {}).get("service") or {}
        name = svc.get("name")
        if name:
            port = (svc.get("port") or {}).get("number") or (svc.get("port") or {}).get("name")
            svcs.append(f"{name}:{port}")
    return svcs


def audit(items: list[dict]) -> dict:
    hosts: dict[str, list[dict]] = defaultdict(list)
    wildcards: list[dict] = []

    for ing in items:
        meta = ing.get("metadata", {})
        spec = ing.get("spec", {})
        claim = {
            "namespace": meta.get("namespace"),
            "name": meta.get("name"),
            "created": meta.get("creationTimestamp"),
            "helmRelease": (meta.get("annotations") or {}).get("meta.helm.sh/release-name"),
        }
        for rule in spec.get("rules", []):
            host = rule.get("host")
            if not host:
                continue
            entry = dict(claim)
            entry["backends"] = backend_services(rule)
            entry["paths"] = [
                p.get("path")
                for p in (rule.get("http") or {}).get("paths", [])
            ]
            if "*" in host:
                wildcards.append(entry)
            else:
                hosts[host].append(entry)

    contested = {}
    for host, claimants in hosts.items():
        if len(claimants) > 1:
            backends = {tuple(sorted(c["backends"])) for c in claimants}
            contested[host] = {
                "claimants": sorted(claimants, key=lambda c: c["created"] or ""),
                "divergentBackends": len(backends) > 1,
                # nginx-ingress effectively honours the oldest claimant.
                "effectiveWinner": min(
                    claimants, key=lambda c: c["created"] or ""
                )["name"],
            }

    return {
        "totalHosts": len(hosts),
        "contestedHostCount": len(contested),
        "contested": dict(sorted(contested.items())),
        "wildcardIngresses": wildcards,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", metavar="PATH", help="write full report to PATH")
    parser.add_argument(
        "--fail-on-contested",
        action="store_true",
        help="exit 1 when any hostname has multiple claimants (CI gate)",
    )
    parser.add_argument(
        "--context", default=None, help="kubectl context (default: current)"
    )
    args = parser.parse_args()

    if args.context:
        subprocess.run(
            ["kubectl", "config", "use-context", args.context],
            check=True,
            capture_output=True,
            text=True,
        )

    report = audit(fetch_ingresses())

    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")

    print(f"hosts surveyed : {report['totalHosts']}")
    print(f"contested      : {report['contestedHostCount']}")
    for host, info in report["contested"].items():
        flag = "DIVERGENT" if info["divergentBackends"] else "same-backend"
        print(f"  {host} [{flag}] winner~{info['effectiveWinner']}")
        for c in info["claimants"]:
            print(f"    - {c['namespace']}/{c['name']} "
                  f"(helm={c['helmRelease']}, created={c['created']}) "
                  f"-> {sorted(set(c['backends']))}")
    for w in report["wildcardIngresses"]:
        print(f"  WILDCARD {w['namespace']}/{w['name']} paths={w['paths']}")

    if args.fail_on_contested and report["contestedHostCount"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

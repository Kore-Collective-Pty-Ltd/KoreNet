#!/usr/bin/env python3
"""Ingress host+path ownership audit (G-P1-006).

For every (host, path, pathType) claimed by more than one Ingress, determine
which claimant nginx will actually serve and whether the losing claimants
have live endpoints. Read-only: kubectl get/list only.

nginx ingress controller merges Ingress resources that share a host. When two
Ingresses define the same host+path, the OLDEST resource (by
creationTimestamp) wins and the newer one is silently inert for that path.
This script reproduces that decision per host+path and flags:

  CONTESTED             - host+path claimed by >1 ingress with DIFFERENT backends
  SAME_BACKEND          - duplicate claim but identical backend service (harmless)
  WINNER_NO_ENDPOINTS   - winning ingress's service has no ready endpoints
                          (deleting the loser would 503)
  LOSER_HAS_ENDPOINTS   - a losing ingress fronts a live service unreachable
                          through this host+path
  GENESIS_HEALTH_DUP    - a *-genesis-health ingress duplicates a path already
                          claimed by a service ingress

Endpoints are counted once via a single `kubectl get endpoints -A` call;
in the Endpoints API, entries under `addresses` are ready by definition.

Usage:
    python Scripts/audit_ingress_host_ownership.py [--json out.json] [--md out.md]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone


def kubectl_json(*args: str):
    out = subprocess.run(
        ["kubectl", *args, "-o", "json"],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def endpoint_ready_map() -> dict[str, int]:
    """Map 'namespace/name' -> count of ready endpoint addresses."""
    eps = kubectl_json("get", "endpoints", "-A")["items"]
    ready: dict[str, int] = {}
    for e in eps:
        ns = e["metadata"]["namespace"]
        name = e["metadata"]["name"]
        n = sum(len(s.get("addresses", [])) for s in e.get("subsets", []))
        ready[f"{ns}/{name}"] = n
    return ready


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--md", dest="md_out")
    ap.add_argument("--fail-on-contested", action="store_true",
                    help="exit 1 when any host+path is claimed by ingresses "
                         "with different backends (CI gate)")
    args = ap.parse_args()

    ings = kubectl_json("get", "ingress", "-A")["items"]
    ready_eps = endpoint_ready_map()

    # (host, path, pathType) -> [claimant refs]
    claims: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    host_claimants: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for ing in ings:
        ns = ing["metadata"]["namespace"]
        name = ing["metadata"]["name"]
        created = ing["metadata"].get("creationTimestamp", "")
        release = ing["metadata"].get("annotations", {}).get(
            "meta.helm.sh/release-name", ""
        )
        managed = ing["metadata"].get("labels", {}).get(
            "app.kubernetes.io/managed-by", ""
        )
        ident = (ns, name)
        for rule in ing["spec"].get("rules", []):
            host = rule.get("host") or "*"
            for p in rule.get("http", {}).get("paths", []):
                path = p.get("path", "/")
                ptype = p.get("pathType", "")
                be = p.get("backend", {}).get("service") or {}
                svc = be.get("name", "")
                claims[(host, path, ptype)].append({
                    "ns": ns, "name": name, "created": created,
                    "release": release, "managedBy": managed,
                    "svc": svc,
                })
                host_claimants[host].add(ident)

    report = {"examinedUtc": datetime.now(timezone.utc).isoformat(),
              "totalHosts": len(host_claimants), "totalIngresses": len(ings),
              "pathCollisions": []}

    def svc_ready(ns: str, svc: str) -> int:
        return ready_eps.get(f"{ns}/{svc}", 0) if svc else 0

    for (host, path, ptype), refs in sorted(claims.items()):
        distinct_ings = {(r["ns"], r["name"]) for r in refs}
        if len(distinct_ings) < 2:
            continue
        # group refs by backend identity
        backends: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for r in refs:
            backends[(r["ns"], r["svc"])].append(r)
        ordered = sorted(refs, key=lambda r: r["created"])
        winner = ordered[0]
        entry = {
            "host": host, "path": path, "pathType": ptype,
            "winner": winner, "claimants": len(distinct_ings),
            "backends": len(backends), "flags": [],
        }
        if len(backends) == 1:
            entry["flags"].append("SAME_BACKEND")
        else:
            entry["flags"].append("CONTESTED")
        w_ready = svc_ready(winner["ns"], winner["svc"])
        entry["winnerEndpoints"] = {"ready": w_ready}
        if w_ready == 0:
            entry["flags"].append("WINNER_NO_ENDPOINTS")
        losers = [r for r in ordered[1:] if (r["ns"], r["svc"]) != (winner["ns"], winner["svc"])]
        seen_losers = set()
        for loser in losers:
            key = (loser["ns"], loser["name"])
            if key in seen_losers:
                continue
            seen_losers.add(key)
            l_ready = svc_ready(loser["ns"], loser["svc"])
            loser["endpoints"] = {"ready": l_ready}
            if l_ready > 0:
                entry["flags"].append("LOSER_HAS_ENDPOINTS")
            if "genesis-health" in loser["name"] or "genesis-health" in winner["name"]:
                entry["flags"].append("GENESIS_HEALTH_DUP")
        entry["losers"] = losers
        report["pathCollisions"].append(entry)

    if args.json_out:
        with open(args.json_out, "w") as fh:
            json.dump(report, fh, indent=2)

    contested = [e for e in report["pathCollisions"] if "CONTESTED" in e["flags"]]
    lines = [
        "# Ingress host+path ownership audit (G-P1-006)",
        f"Generated: {report['examinedUtc']}",
        f"Hosts: {report['totalHosts']} | Ingresses: {report['totalIngresses']} | "
        f"Path collisions: {len(report['pathCollisions'])} "
        f"(contested backends: {len(contested)})",
        "",
        "| Host+Path | Winner | Winner ready | Claimants | Backends | Flags |",
        "|---|---|---|---|---|---|",
    ]
    for e in report["pathCollisions"]:
        w = e["winner"]
        lines.append(
            f"| `{e['host']}{e['path']}` ({e['pathType']}) | "
            f"{w['ns']}/{w['name']} -> {w['svc']} ({w['created'][:10]}) | "
            f"{e['winnerEndpoints']['ready']} | {e['claimants']} | {e['backends']} | "
            f"{', '.join(e['flags']) or '-'} |"
        )
    if args.md_out:
        with open(args.md_out, "w") as fh:
            fh.write("\n".join(lines) + "\n")

    flagged = [e for e in report["pathCollisions"] if e["flags"] != ["SAME_BACKEND"]]
    print(f"hosts={report['totalHosts']} ingresses={report['totalIngresses']} "
          f"pathCollisions={len(report['pathCollisions'])} "
          f"contested={len(contested)} flagged={len(flagged)}")
    for e in flagged[:40]:
        print(f"  {e['host']}{e['path']}: {','.join(e['flags'])} "
              f"winner={e['winner']['ns']}/{e['winner']['name']}")
    if args.fail_on_contested and contested:
        print(f"FAIL: {len(contested)} contested host+path claims", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

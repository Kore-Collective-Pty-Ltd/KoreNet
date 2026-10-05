#!/usr/bin/env python3
"""Merge a fleet inventory pass dir (from generate_omegafinal_software_inventory
--all-contexts) into the single-file observed-software-inventory snapshot the
estate builder consumes.

Provenance: every workload is tagged with its source context; the merged file
carries the per-cluster payload hashes and the pass summary hash so the
evidence chain back to the fleet capture is verifiable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fleet-dir", type=Path, required=True,
                    help="output dir from --all-contexts capture")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    summary_path = args.fleet_dir / "summary.json"
    pass_dirs = sorted(args.fleet_dir.glob("pass-*"))
    if not summary_path.exists() or not pass_dirs:
        print("fleet dir must contain summary.json and pass-* dirs",
              file=sys.stderr)
        return 2

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    pass_dir = pass_dirs[-1]
    unreachable = [
        c["context"] for p in summary.get("passes", [])
        for c in p.get("clusters", []) if c.get("status") != "OBSERVED"
    ]

    workloads, ingresses, nodes, images = [], [], [], set()
    hashes = {}
    for f in sorted(pass_dir.glob("cluster-*.json")):
        inv = json.loads(f.read_text(encoding="utf-8"))
        ctx = (inv.get("source") or {}).get("context") or f.stem
        hashes[ctx] = inv.get("payloadSha256")
        for w in inv.get("workloads") or []:
            w["context"] = ctx
            # Normalize for captures made before the desiredReplicas fix:
            # absent spec.replicas on Deployment/StatefulSet means 1, not 0.
            if (w.get("desiredReplicas") is None
                    and w.get("kind") in ("Deployment", "StatefulSet")):
                w["desiredReplicas"] = 1
            workloads.append(w)
        for i in inv.get("ingresses") or []:
            i["context"] = ctx
            ingresses.append(i)
        for n in inv.get("cloudNodes") or []:
            n["context"] = ctx
            nodes.append(n)
        images.update(inv.get("images") or [])

    workloads.sort(key=lambda w: (w.get("namespace") or "", w.get("kind") or "",
                                  w.get("name") or "", w.get("context") or ""))
    merged = {
        "schema": "korenet.omegafinal-observed-software-inventory/v1",
        "capturedAtUtc": max(c.get("capturedAtUtc") or ""
                             for f in pass_dir.glob("cluster-*.json")
                             for c in [json.loads(f.read_text(
                                 encoding="utf-8"))]),
        "source": {
            "type": "KUBERNETES_API_READ",
            "fleetCorrelationId": summary.get("correlationId"),
            "contexts": sorted(hashes),
            "unreachableContexts": unreachable,
            "readOnly": True,
        },
        "status": "OBSERVED_LIVE" if not unreachable
                  else "OBSERVED_LIVE_PARTIAL",
        "scope": "SOFTWARE_AND_LOGICAL_CLOUD_INFRASTRUCTURE_ONLY",
        "counts": {
            "workloads": len(workloads),
            "images": len(images),
            "ingresses": len(ingresses),
            "cloudNodes": len(nodes),
            "nodes": len(nodes),  # legacy key kept for older consumers
            "namespaces": len({w.get("namespace") for w in workloads}),
            "contextsObserved": len(hashes),
            "contextsUnreachable": len(unreachable),
        },
        "clusterEvidenceHashes": hashes,
        "fleetSummarySha256": _sha256(summary),
        "workloads": workloads,
        "images": sorted(images),
        "ingresses": ingresses,
        "cloudNodes": nodes,
    }
    merged["payloadSha256"] = _sha256(
        {k: v for k, v in merged.items() if k != "payloadSha256"})

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(merged, indent=1) + "\n",
                           encoding="utf-8")
    print(json.dumps({"output": str(args.output),
                      "status": merged["status"],
                      "counts": merged["counts"],
                      "payloadSha256": merged["payloadSha256"]},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

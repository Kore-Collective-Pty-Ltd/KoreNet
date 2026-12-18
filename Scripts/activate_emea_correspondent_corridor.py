#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deploy and activate an EMEA correspondent corridor: edge node, routing, vault pairing, sovereign stack."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_infrastructure.sovereign.regional_edge_nodes import (  # noqa: E402
    DEFAULT_EDGE_ROUTES,
    REGIONAL_EDGE_SPECS,
)
from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import bank_by_key  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Activate EMEA correspondent edge + corridor")
    parser.add_argument("--bank", required=True, help="Registry key: barclays, hsbc-uk, ing, ...")
    parser.add_argument("--correlation-id", default="")
    args = parser.parse_args()

    bank = bank_by_key(args.bank)
    cid = args.correlation_id or f"SOV-EMEA-{bank.key.upper().replace('-', '')}-{uuid.uuid4().hex[:12].upper()}"
    evidence_dir = EVIDENCE_ROOT / f"emea_correspondent_edge_{bank.key}_{cid}"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report: dict = {"correlationId": cid, "bank": bank.key, "swift": bank.swift, "steps": []}

    gen = subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    report["steps"].append({"generateEdgeArtifacts": gen.returncode == 0})

    region_key = f"emea_{bank.key.replace('-', '_')}"
    spec = REGIONAL_EDGE_SPECS.get(region_key, {})
    routes = [
        r
        for r in DEFAULT_EDGE_ROUTES
        if r.get("from") == bank.edge_node_id
        or r.get("to") == bank.edge_node_id
        or str(r.get("vaultId", "")) == bank.vault_id
        or r.get("bic") == bank.swift
    ]
    report["edgeNode"] = spec
    report["regionKey"] = region_key
    report["routeCount"] = len(routes)
    report["routes"] = routes

    deploy = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "Scripts" / "deploy_local_regional_edge_nodes.py"),
            "--skip-docker",
            "--correlation-id",
            cid,
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    report["steps"].append(
        {
            "sovereignEdgeDeploy": deploy.returncode == 0,
            "stdout": (deploy.stdout or "")[-600:],
        }
    )

    activate = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "Scripts" / "run_targeted_corridor_activations.py"),
            "--swift-filter",
            bank.swift,
            "--correlation-id",
            cid,
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=600,
    )
    report["steps"].append(
        {
            "corridorActivation": activate.returncode == 0,
            "stdout": (activate.stdout or "")[-1200:],
        }
    )

    report["generatedAt"] = datetime.now(timezone.utc).isoformat()
    ok = all(
        step.get("generateEdgeArtifacts") is True
        or step.get("sovereignEdgeDeploy") is True
        or step.get("corridorActivation") is True
        for step in report["steps"]
        if isinstance(step, dict)
    )
    report["overallOk"] = ok and spec.get("edge_id") == bank.edge_node_id
    out_path = evidence_dir / "activation_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"evidence": str(out_path), "overallOk": report["overallOk"]}, indent=2))
    return 0 if report["overallOk"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

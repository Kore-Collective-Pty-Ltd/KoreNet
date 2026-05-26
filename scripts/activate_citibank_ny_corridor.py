#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deploy and activate Citibank NY corridor: edge node, routing, vault pairing, sovereign stack."""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = REPO_ROOT / "deployments" / "sovereign_evidence" / "citibank_ny"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))


def main() -> int:
    cid = f"SOV-CITI-NY-{uuid.uuid4().hex[:12].upper()}"
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    report: dict = {"correlationId": cid, "steps": []}

    gen = subprocess.run(
        [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    report["steps"].append(
        {
            "generateEdgeArtifacts": gen.returncode == 0,
            "stdout": (gen.stdout or "")[-800:],
            "stderr": (gen.stderr or "")[-400:],
        }
    )

    from korenet_infrastructure.sovereign.regional_edge_nodes import (  # noqa: E402
        REGIONAL_EDGE_SPECS,
        DEFAULT_EDGE_ROUTES,
    )

    citi_spec = REGIONAL_EDGE_SPECS.get("us_citibank_ny", {})
    citi_vault_prefix = "CITIUS33_"
    citi_routes = [
        r
        for r in DEFAULT_EDGE_ROUTES
        if r.get("from") == "edge-citibank-ny-eastus"
        or r.get("to") == "edge-citibank-ny-eastus"
        or str(r.get("vaultId", "")).startswith(citi_vault_prefix)
        or r.get("vaultId") == "CITIUS33_CORRIDOR"
    ]
    report["currencies"] = ["USD"]
    report["jurisdictionLabel"] = "NAM"
    report["vaultIds"] = list(
        {r.get("vaultId") for r in citi_routes if r.get("vaultId")}
    )
    report["edgeNode"] = citi_spec
    report["routeCount"] = len(citi_routes)
    report["routes"] = citi_routes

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
            "CITIUS33",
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
            "stderr": (activate.stderr or "")[-400:],
        }
    )

    report["timestamp"] = datetime.now(timezone.utc).isoformat()
    out = EVIDENCE / f"citibank-ny-alignment-{cid}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": cid, "evidence": str(out), "edgeId": citi_spec.get("edge_id")}, indent=2))
    ok = all(s.get("generateEdgeArtifacts") and s.get("sovereignEdgeDeploy") for s in report["steps"][:2])
    ok = ok and report["steps"][-1].get("corridorActivation", False)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

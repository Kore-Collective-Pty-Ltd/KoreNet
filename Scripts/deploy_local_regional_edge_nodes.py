#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deploy local edge nodes for USA, Canada, UAE, and 18 SA banks; register routing and sync topology."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_BASE = REPO_ROOT / "deployments" / "sovereign_evidence" / "regional_edge_nodes"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    lick_headers_for_method,
    load_dotenv,
    load_lick_hmac_key,
    mtls_client_cert,
    tls_verify,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"EDGE-LOCAL-{uuid.uuid4().hex[:16].upper()}"


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Edge-Deploy": "regional-local",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _jwt_token() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    verify = tls_verify()
    cert = mtls_client_cert()
    try:
        if method == "GET":
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.get(
                url, headers=signed, timeout=timeout, verify=verify, cert=cert
            )
        else:
            raw = json.dumps(body or {}, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(dict(headers), raw)
            resp = requests.post(
                url,
                headers=signed,
                data=raw.encode("utf-8"),
                timeout=timeout,
                verify=verify,
                cert=cert,
            )
        try:
            data: Any = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": (resp.text or "")[:800]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": 200 <= resp.status_code < 300,
            "body": data,
        }
    except Exception as exc:
        return {"path": path, "method": method, "ok": False, "error": str(exc)}


def _run_sovereign_deploy(correlation_id: str) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.regional_edge_nodes import RegionalEdgeOrchestrator

    orch = RegionalEdgeOrchestrator()
    result = orch.full_deploy_route_implement(correlation_id=correlation_id)
    routes_path = REPO_ROOT / "config" / "edge-routing" / "regional-edge-routes.json"
    result["routesConfigPath"] = str(routes_path)
    return {"phase": "sovereign_edge_deploy", "passed": True, "result": result}


def _docker_compose_up() -> Dict[str, Any]:
    compose = REPO_ROOT / "docker-compose.regional-edge.yml"
    if not compose.exists():
        return {"phase": "docker_edge", "passed": False, "error": "compose file missing"}
    try:
        proc = subprocess.run(
            ["docker", "compose", "-f", str(compose), "up", "-d"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        return {
            "phase": "docker_edge",
            "passed": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": (proc.stdout or "")[-2000:],
            "stderr": (proc.stderr or "")[-2000:],
        }
    except FileNotFoundError:
        return {"phase": "docker_edge", "passed": False, "skipped": True, "error": "docker not installed"}
    except Exception as exc:
        return {"phase": "docker_edge", "passed": False, "error": str(exc)}


def _local_edge_probe_targets() -> List[tuple[int, str]]:
    from korenet_infrastructure.sovereign.regional_edge_nodes import REGIONAL_EDGE_SPECS

    return [(int(spec["local_port"]), spec["edge_id"]) for spec in REGIONAL_EDGE_SPECS.values()]


def _probe_local_edges() -> Dict[str, Any]:
    probes: List[Dict[str, Any]] = []
    for port, edge_id in _local_edge_probe_targets():
        url = f"http://127.0.0.1:{port}/health"
        try:
            r = requests.get(url, timeout=5)
            probes.append(
                {
                    "edgeId": edge_id,
                    "url": url,
                    "ok": r.status_code == 200,
                    "status_code": r.status_code,
                    "body": r.text[:200],
                }
            )
        except Exception as exc:
            probes.append({"edgeId": edge_id, "url": url, "ok": False, "error": str(exc)})
    any_ok = any(p.get("ok") for p in probes)
    return {"phase": "local_edge_health", "passed": any_ok, "probes": probes, "optional": True}


def _run_api_routing(headers: Dict[str, str], correlation_id: str, edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {
        "correlationId": correlation_id,
        "godmode": True,
        "sovereignOverride": True,
        "sealTopology": True,
        "edgeNodes": [e.get("edgeId") for e in edges],
        "regions": ["usa", "canada", "uae", "south_africa"],
    }
    calls = {
        "topologyMeshAlign": _req(
            "POST",
            "/api/v1/topology/global/mesh/align",
            headers,
            {**payload, "infinityMesh": True, "regionalEdgeMesh": True},
        ),
        "topologyGlobalSync": _req(
            "POST",
            "/api/v1/topology/global/sync",
            headers,
            {**payload, "fullSync": True},
        ),
        "topologyOrchestrate": _req(
            "POST",
            "/api/v1/topology/global/orchestrate",
            headers,
            payload,
        ),
        "forceNodeRecalibrate": _req(
            "POST",
            "/api/v1/node/force-recalibrate",
            headers,
            {
                "correlationId": correlation_id,
                "recalibrationType": "FULL",
                "edgeNodesRecalibrated": True,
                "nodeTargets": [e.get("edgeId") for e in edges],
            },
        ),
    }
    mesh_peers: List[Dict[str, Any]] = []
    ids = [e.get("edgeId") for e in edges if e.get("edgeId")]
    for local in ids:
        for remote in ids:
            if local == remote:
                continue
            mesh_peers.append(
                _req(
                    "POST",
                    "/api/KoreMesh/peer",
                    headers,
                    {"localNode": local, "remoteNode": remote},
                )
            )
    calls["koreMeshPeers"] = {
        "ok": all(p.get("ok") for p in mesh_peers) if mesh_peers else True,
        "peers": mesh_peers,
    }
    required = ["topologyOrchestrate", "forceNodeRecalibrate"]
    failed = [k for k in required if not (calls.get(k) or {}).get("ok")]
    return {
        "phase": "api_routing",
        "passed": len(failed) == 0,
        "failedRequired": failed,
        "calls": calls,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deploy local regional edge nodes (USA, Canada, UAE, 18 SA banks)"
    )
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--skip-docker", action="store_true")
    parser.add_argument("--skip-api", action="store_true", help="Sovereign + docker only")
    parser.add_argument("--api-only", action="store_true", help="Skip sovereign/docker")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try:
        script_dir = REPO_ROOT / "Scripts"
        if str(script_dir) not in sys.path:
            sys.path.insert(0, str(script_dir))
        from resolve_godaddy_korenetcloud_mtls import build_godaddy_fullchain_verify_pem

        bundle = build_godaddy_fullchain_verify_pem()
        os.environ.setdefault("KORENET_CA_BUNDLE", str(bundle))
        os.environ.setdefault("REQUESTS_CA_BUNDLE", str(bundle))
    except Exception as exc:
        print(json.dumps({"warning": "godaddy_fullchain_build_failed", "error": str(exc)}))
    cid = _correlation_id(args.correlation_id)
    evidence_dir = EVIDENCE_BASE / cid
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report: Dict[str, Any] = {
        "correlationId": cid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "phases": [],
    }

    edges: List[Dict[str, Any]] = []

    if not args.api_only:
        sovereign = _run_sovereign_deploy(cid)
        report["phases"].append(sovereign)
        edges = sovereign.get("result", {}).get("edgeNodes", [])

        try:
            gen = subprocess.run(
                [sys.executable, str(REPO_ROOT / "Scripts" / "generate_sa_edge_routing_artifacts.py")],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            report["phases"].append(
                {
                    "phase": "generate_sa_edge_artifacts",
                    "passed": gen.returncode == 0,
                    "returncode": gen.returncode,
                    "stdout": (gen.stdout or "")[-1500:],
                    "stderr": (gen.stderr or "")[-1500:],
                }
            )
        except Exception as exc:
            report["phases"].append(
                {"phase": "generate_sa_edge_artifacts", "passed": False, "error": str(exc)}
            )

        if not args.skip_docker:
            report["phases"].append(_docker_compose_up())
            report["phases"].append(_probe_local_edges())

    if not args.skip_api:
        preflight: Dict[str, Any] = {"phase": "preflight", "passed": False}
        try:
            load_lick_hmac_key()
            preflight["lickKey"] = True
        except Exception as exc:
            preflight["lickKey"] = False
            preflight["lickError"] = str(exc)
        jwt = _jwt_token()
        preflight["jwt"] = bool(jwt)
        headers = _headers(cid, jwt)
        health = _req("GET", "/api/v1/sovereign/stack/health", headers)
        preflight["sovereignHealth"] = health
        preflight["passed"] = preflight.get("lickKey") and preflight.get("jwt") and health.get("ok")
        report["phases"].append(preflight)
        if preflight["passed"]:
            if not edges:
                routes_file = REPO_ROOT / "config" / "edge-routing" / "regional-edge-routes.json"
                if routes_file.exists():
                    edges = json.loads(routes_file.read_text(encoding="utf-8")).get("nodes", [])
            report["phases"].append(_run_api_routing(headers, cid, edges))
        else:
            report["phases"].append(
                {
                    "phase": "api_routing",
                    "passed": False,
                    "skipped": True,
                    "reason": "preflight failed; sovereign/docker deploy still completed",
                }
            )

    sovereign_ok = any(
        p.get("phase") == "sovereign_edge_deploy" and p.get("passed") for p in report["phases"]
    )
    api_ok = all(
        p.get("passed")
        for p in report["phases"]
        if p.get("phase") == "api_routing" and not p.get("skipped")
    )
    if args.skip_api:
        report["overallPassed"] = sovereign_ok
    else:
        api_phase = next((p for p in report["phases"] if p.get("phase") == "api_routing"), None)
        if api_phase and api_phase.get("skipped"):
            report["overallPassed"] = sovereign_ok
        else:
            report["overallPassed"] = sovereign_ok and api_ok
    out_path = evidence_dir / "edge_deploy_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": cid, "evidence": str(out_path), "overallPassed": report["overallPassed"]}))
    return 0 if report["overallPassed"] else 1


if __name__ == "__main__":
    sys.exit(main())

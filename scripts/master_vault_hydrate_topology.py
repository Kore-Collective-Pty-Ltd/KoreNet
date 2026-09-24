#!/usr/bin/env python3
"""
Master vault sync + full topology hydrate/deploy for production.

Canonical sources (read-only at runtime):
  - Live graph: KoreNet.Topology TopologyDiscoveryService (PostgreSQL)
  - Blueprint: KoreNet.Topology/Blueprints/life-topology.blueprint.json
  - Regional deploy model: korenet_infrastructure/sovereign/topology_orchestrator.py (REGIONS)
  - Helm flags: Infrastructure/helm/KoreNet-umbrella/values.yaml (topologyHydration)
  - Master vault id: KV-MASTER-EUR-500B (korevault-master chart / vault_sync scripts)

Evidence: deployments/sovereign_evidence/topology/<correlationId>/
Fail-closed. No payment execution. correlationId on every HTTP call.
"""
from __future__ import annotations

import argparse
import importlib.util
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
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    lick_headers_for_method,
    load_dotenv,
    load_lick_hmac_key,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
MASTER_VAULT_ID = os.getenv("MASTER_VAULT_ID", "KV-MASTER-EUR-500B")
EVIDENCE_BASE = REPO_ROOT / "deployments" / "sovereign_evidence" / "topology"

TOPOLOGY_GLOBAL_PHASES: List[tuple[str, str]] = [
    ("hydration_check", "/api/v1/topology/global/hydration/check"),
    ("mesh_align", "/api/v1/topology/global/mesh/align"),
    ("topology_sync", "/api/v1/topology/global/sync"),
    ("topology_analyze", "/api/v1/topology/global/analyze"),
    ("fleet_bind", "/api/v1/topology/global/fleet/bind"),
    ("topology_orchestrate", "/api/v1/topology/global/orchestrate"),
]


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"TOPO-HYDRATE-{uuid.uuid4().hex[:16].upper()}"


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        return os.getenv("KORENET_JWT_TOKEN") or None


def _req(
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    signed = lick_headers_for_method(headers, method, body)
    try:
        if method == "GET":
            resp = requests.get(url, headers=signed, timeout=timeout)
        else:
            payload = body or {}
            raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            signed = apply_lick_headers(signed, raw)
            resp = requests.post(url, headers=signed, data=raw.encode("utf-8"), timeout=timeout)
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


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _run_sovereign_topology() -> Dict[str, Any]:
    path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "topology_orchestrator.py"
    mod = _load_module(path, "_sovereign_topo")
    topo = mod.TopologyOrchestrator()
    result = topo.full_deploy_hydrate_sync()
    dep = result.get("deployment") or {}
    hyd = result.get("hydration") or {}
    sync = result.get("sync") or {}
    ull = result.get("ull_broadcast") or {}
    status = str(result.get("overall_status", "")).upper()
    passed = status in (
        "COMPLETED",
        "SUCCESS",
        "OK",
        "HYDRATED",
        "DEPLOYED",
        "FULLY_OPERATIONAL",
    )
    return {
        "phase": "sovereign_topology_deploy_hydrate_sync",
        "passed": passed,
        "overallStatus": result.get("overall_status"),
        "counts": {
            "regionsDeployed": dep.get("regions_deployed"),
            "totalBanks": dep.get("total_banks"),
            "totalCorridors": dep.get("total_corridors"),
            "nodesSynced": sync.get("total_nodes_synced"),
            "corridorsBroadcast": ull.get("corridors_broadcast"),
            "globalLiquidity": hyd.get("total_global_liquidity"),
        },
        "result": result,
    }


def _run_sovereign_master_vault_sync() -> Dict[str, Any]:
    path = REPO_ROOT / "korenet_infrastructure" / "sovereign" / "master_vault_sync.py"
    mod = _load_module(path, "_sovereign_mvs")
    sync = mod.MasterVaultSync()
    result = sync.sync_all_nodes()
    status = str(getattr(result, "status", "")).upper()
    passed = status in ("CONSENSUS", "SYNCED", "COMPLETED")
    return {
        "phase": "sovereign_master_vault_sync",
        "passed": passed,
        "masterVaultNodes": mod.VAULT_NODES,
        "syncId": getattr(result, "sync_id", None),
        "nodesSynced": getattr(result, "nodes_synced", None),
        "nodesDiverged": getattr(result, "nodes_diverged", None),
        "consensusHash": getattr(result, "consensus_hash", None),
        "status": getattr(result, "status", None),
        "evidencePath": getattr(result, "evidence_path", None),
    }


def _extract_topology_metrics(body: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(body, dict):
        return {}
    keys = (
        "nodes",
        "liveNodes",
        "corridors",
        "liveEdges",
        "blueprintNodes",
        "blueprintEdges",
        "hydrated",
        "synced",
        "orchestrated",
        "status",
    )
    return {k: body[k] for k in keys if k in body}


def run(
    correlation_id: str,
    *,
    skip_sovereign: bool,
    skip_api: bool,
    skip_deploy: bool,
    helm_release: str,
    helm_namespace: str,
) -> Dict[str, Any]:
    load_dotenv(REPO_ROOT)
    if os.environ.get("KORE_LICK_HMAC_KEY") and not os.environ.get("LICK_HMAC_KEY"):
        os.environ["LICK_HMAC_KEY"] = os.environ["KORE_LICK_HMAC_KEY"]
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "masterVaultId": MASTER_VAULT_ID,
        "canonicalSources": [
            "KoreNet.Topology/Blueprints/life-topology.blueprint.json",
            "TopologyDiscoveryService (PostgreSQL)",
            "korenet_infrastructure/sovereign/topology_orchestrator.py",
            "Infrastructure/helm/KoreNet-umbrella/values.yaml#topologyHydration",
            "Infrastructure/helm/KoreNet-umbrella/charts/korevault-master (MASTER_VAULT_ID)",
        ],
        "phases": [],
        "topologyCounts": {},
        "helm": {},
    }

    preflight: Dict[str, Any] = {"phase": "preflight", "passed": False, "checks": {}}
    try:
        load_lick_hmac_key()
        preflight["checks"]["lickKey"] = {"ok": True}
    except Exception as exc:
        preflight["checks"]["lickKey"] = {"ok": False, "error": str(exc)}

    jwt = _jwt_token()
    preflight["checks"]["jwt"] = {"ok": bool(jwt), "source": "generate_superadmin_jwt_token" if jwt else None}
    headers = _headers(correlation_id, jwt)
    health = _req("GET", "/api/v1/sovereign/stack/health", headers)
    preflight["checks"]["sovereignStackHealth"] = health
    preflight["passed"] = (
        preflight["checks"]["lickKey"].get("ok")
        and preflight["checks"]["jwt"].get("ok")
        and health.get("ok")
    )
    report["phases"].append(preflight)
    if not preflight["passed"]:
        report["overallPassed"] = False
        return report

    if not skip_sovereign:
        for runner in (_run_sovereign_master_vault_sync, _run_sovereign_topology):
            try:
                report["phases"].append(runner())
            except Exception as exc:
                report["phases"].append(
                    {"phase": runner.__name__, "passed": False, "error": str(exc)}
                )

    api_calls: Dict[str, Any] = {}
    if not skip_api:
        api_calls["vaultSync"] = _req(
            "POST",
            "/api/v1/vault/sync",
            headers,
            {
                "global": True,
                "godmode": True,
                "correlationId": correlation_id,
                "masterVaultId": MASTER_VAULT_ID,
            },
        )
        api_calls["saTopologyHydrate"] = _req(
            "POST",
            "/api/v1/sa-topology/hydrate",
            headers,
            {"correlationId": correlation_id, "sovereignOverride": True},
        )
        api_calls["saTopologySyncLedgers"] = _req(
            "POST",
            "/api/v1/sa-topology/sync-ledgers",
            headers,
            {"correlationId": correlation_id},
        )
        for name, path in TOPOLOGY_GLOBAL_PHASES:
            api_calls[name] = _req(
                "POST",
                path,
                headers,
                {
                    "correlationId": correlation_id,
                    "sovereignOverride": True,
                    "godmode": True,
                    "execution_id": correlation_id,
                },
            )

        orchestrate = api_calls.get("topology_orchestrate") or {}
        analyze = api_calls.get("topology_analyze") or {}
        sync_phase = api_calls.get("topology_sync") or {}
        mesh = api_calls.get("mesh_align") or {}
        for label, call in (
            ("orchestrate", orchestrate),
            ("analyze", analyze),
            ("sync", sync_phase),
            ("mesh", mesh),
        ):
            body = (call.get("body") or {}) if call.get("ok") else {}
            metrics = _extract_topology_metrics(body)
            if metrics:
                report["topologyCounts"][label] = metrics

        required = ["vaultSync", "topology_sync", "topology_orchestrate"]
        failed = [k for k in required if not (api_calls.get(k) or {}).get("ok")]
        report["phases"].append(
            {
                "phase": "production_api_master_vault_topology",
                "passed": len(failed) == 0,
                "failedRequired": failed,
                "calls": api_calls,
            }
        )

    if not skip_deploy:
        helm_chart = REPO_ROOT / "Infrastructure" / "helm" / "KoreNet-umbrella"
        report["helm"]["chart"] = str(helm_chart)
        report["helm"]["release"] = helm_release
        report["helm"]["namespace"] = helm_namespace
        try:
            hist = subprocess.run(
                [
                    "helm",
                    "history",
                    helm_release,
                    "-n",
                    helm_namespace,
                    "-o",
                    "json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=str(REPO_ROOT),
            )
            if hist.returncode == 0 and hist.stdout.strip():
                revisions = json.loads(hist.stdout)
                if revisions:
                    latest = revisions[-1]
                    report["helm"]["revisionBefore"] = latest.get("revision")
        except Exception as exc:
            report["helm"]["revisionBeforeError"] = str(exc)

        upgrade = subprocess.run(
            [
                "helm",
                "upgrade",
                helm_release,
                str(helm_chart),
                "-n",
                helm_namespace,
                "--reuse-values",
                "--set",
                "topologyHydration.enabled=true",
                "--wait",
                "--timeout",
                "10m",
            ],
            capture_output=True,
            text=True,
            timeout=660,
            cwd=str(REPO_ROOT),
        )
        report["helm"]["upgradeExitCode"] = upgrade.returncode
        report["helm"]["upgradeStdout"] = (upgrade.stdout or "")[-2000:]
        report["helm"]["upgradeStderr"] = (upgrade.stderr or "")[-2000:]
        report["helm"]["passed"] = upgrade.returncode == 0
        if upgrade.returncode == 0:
            try:
                hist2 = subprocess.run(
                    [
                        "helm",
                        "history",
                        helm_release,
                        "-n",
                        helm_namespace,
                        "-o",
                        "json",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                if hist2.returncode == 0:
                    revisions = json.loads(hist2.stdout)
                    if revisions:
                        report["helm"]["revisionAfter"] = revisions[-1].get("revision")
            except Exception:
                pass
    else:
        report["helm"]["skipped"] = True

    report["overallPassed"] = all(p.get("passed") for p in report["phases"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Master vault sync + topology hydrate (production, fail-gated)"
    )
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--skip-sovereign", action="store_true")
    parser.add_argument("--skip-api", action="store_true")
    parser.add_argument("--skip-deploy", action="store_true", help="Skip helm upgrade")
    parser.add_argument("--helm-release", default=os.getenv("KORENET_HELM_RELEASE", "korenet"))
    parser.add_argument("--helm-namespace", default=os.getenv("KORENET_HELM_NAMESPACE", "korenet"))
    args = parser.parse_args()

    correlation_id = _correlation_id(args.correlation_id)
    evidence_dir = EVIDENCE_BASE / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report = run(
        correlation_id,
        skip_sovereign=args.skip_sovereign,
        skip_api=args.skip_api,
        skip_deploy=args.skip_deploy,
        helm_release=args.helm_release,
        helm_namespace=args.helm_namespace,
    )

    summary_path = evidence_dir / "master_vault_topology_summary.json"
    summary_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "evidence": str(summary_path),
                "masterVaultId": MASTER_VAULT_ID,
                "topologyCounts": report.get("topologyCounts"),
                "overallPassed": report.get("overallPassed"),
                "helm": report.get("helm"),
            },
            indent=2,
        )
    )
    return 0 if report.get("overallPassed") else 1


if __name__ == "__main__":
    raise SystemExit(main())

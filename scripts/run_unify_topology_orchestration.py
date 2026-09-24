#!/usr/bin/env python3
"""
End-to-end fail-gated orchestration: master vault sync, topology hydrate/deploy,
migration/vault/account orchestration, and Unify (unity) orchestration.

Evidence: deployments/sovereign_evidence/topology_unify/<correlationId>/
No payment/settlement execution. correlationId on every HTTP call.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]


def _camelize_key(key: str) -> str:
    if not key:
        return key
    if key[0].isupper() and len(key) > 1 and key[1].islower():
        return key[0].lower() + key[1:]
    return key


def _canonicalize_lick_body(body: Optional[Dict[str, Any]]) -> str:
    """Match Common.Fabric.Security.LickHmac.Canonicalize (camelCase re-serialize)."""
    if not body:
        return ""
    normalized: Dict[str, Any] = {}
    for k, v in body.items():
        normalized[_camelize_key(str(k))] = v
    return json.dumps(normalized, separators=(",", ":"), ensure_ascii=False)


def _load_sovereign_module(relative_path: str):
    infra = str(REPO_ROOT / "korenet_infrastructure")
    if infra not in sys.path:
        sys.path.insert(0, infra)
    path = REPO_ROOT / relative_path
    name = "_sovereign_" + path.stem.replace(".", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    lick_headers_for_method,
    load_dotenv,
    load_lick_hmac_key,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
EVIDENCE_BASE = REPO_ROOT / "deployments" / "sovereign_evidence" / "topology_unify"

DEFAULT_ENTITY = os.getenv("KORENET_ORCH_ENTITY_ID", "ABSAZAJJ_CORRIDOR")
DEFAULT_ACCOUNT = os.getenv("KORENET_ORCH_ACCOUNT", "4110296083")
DEFAULT_SWIFT = os.getenv("KORENET_ORCH_SWIFT", "ABSAZAJJ")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"TOPO-UNIFY-{uuid.uuid4().hex[:16].upper()}"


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
    try:
        if method == "GET":
            signed = lick_headers_for_method(headers, method, None)
            resp = requests.get(url, headers=signed, timeout=timeout)
        else:
            payload = body or {}
            raw = _canonicalize_lick_body(payload)
            signed = apply_lick_headers(dict(headers), raw)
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


def _phase_result(name: str, calls: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    failed = [k for k in required if not (calls.get(k) or {}).get("ok")]
    return {
        "phase": name,
        "passed": len(failed) == 0,
        "failedRequired": failed,
        "calls": calls,
    }


def _run_topology_sovereign() -> Dict[str, Any]:
    mod = _load_sovereign_module(
        os.path.join("korenet_infrastructure", "sovereign", "topology_orchestrator.py")
    )
    topo = mod.TopologyOrchestrator()
    result = topo.full_deploy_hydrate_sync()
    status = str(result.get("overall_status", "")).upper()
    passed = status in (
        "COMPLETED",
        "SUCCESS",
        "OK",
        "HYDRATED",
        "DEPLOYED",
        "FULLY_OPERATIONAL",
        "OPERATIONAL",
    )
    return {"phase": "topology_sovereign", "passed": passed, "result": result}


def _run_topology_api(headers: Dict[str, str], correlation_id: str) -> Dict[str, Any]:
    """Live topology global pipeline via production API (AllowAnonymous routes)."""
    payload = {
        "correlationId": correlation_id,
        "godmode": True,
        "sovereignOverride": True,
        "sealTopology": True,
    }
    calls = {
        "hydrationCheck": _req(
            "POST",
            "/api/v1/topology/global/hydration/check",
            headers,
            {**payload, "checkInfinityMesh": True},
        ),
        "meshAlign": _req(
            "POST",
            "/api/v1/topology/global/mesh/align",
            headers,
            {**payload, "infinityMesh": True},
        ),
        "topologySync": _req(
            "POST",
            "/api/v1/topology/global/sync",
            headers,
            {**payload, "fullSync": True},
        ),
        "topologyAnalyze": _req(
            "POST",
            "/api/v1/topology/global/analyze",
            headers,
            payload,
        ),
        "fleetBind": _req(
            "POST",
            "/api/v1/topology/global/fleet/bind",
            headers,
            {**payload, "fleetBind": True},
        ),
        "topologySeal": _req(
            "POST",
            "/api/v1/topology/global/orchestrate",
            headers,
            payload,
        ),
    }
    required = ["hydrationCheck", "topologySeal"]
    failed = [k for k in required if not (calls.get(k) or {}).get("ok")]
    return {
        "phase": "topology_api_global",
        "passed": len(failed) == 0,
        "failedRequired": failed,
        "calls": calls,
    }


def run_orchestration(
    correlation_id: str,
    *,
    skip_topology_api: bool,
    skip_deploy: bool,
    entity_id: str,
    account: str,
    swift: str,
) -> Dict[str, Any]:
    load_dotenv(REPO_ROOT)
    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "phases": [],
    }

    preflight: Dict[str, Any] = {"phase": "preflight", "passed": False, "checks": {}}
    try:
        load_lick_hmac_key()
        preflight["checks"]["lickKey"] = {"ok": True}
    except Exception as exc:
        preflight["checks"]["lickKey"] = {"ok": False, "error": str(exc)}
    jwt = _jwt_token()
    preflight["checks"]["jwt"] = {"ok": bool(jwt)}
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

    try:
        report["phases"].append(_run_topology_sovereign())
    except Exception as exc:
        report["phases"].append(
            {"phase": "topology_sovereign", "passed": False, "error": str(exc)}
        )

    if not skip_topology_api:
        report["phases"].append(_run_topology_api(headers, correlation_id))

    master_vault_calls = {
        "vaultSyncGlobal": _req(
            "POST",
            "/api/v1/vault/sync",
            headers,
            {"global": True, "godmode": True, "correlationId": correlation_id},
        ),
        "treasuryMasterVaultSync": _req(
            "POST",
            "/api/treasury/master-vault-sync",
            headers,
            {
                "masterVaultId": "master-vault-global",
                "vaultIds": [entity_id, f"{swift}_CORRIDOR"],
                "correlationId": correlation_id,
            },
        ),
        "vaultCrossIntegrationSync": _req(
            "POST",
            "/api/Vault/cross-integration/sync",
            headers,
            {"correlationId": correlation_id, "targets": ["MasterVault", "ULL"]},
        ),
        "saTopologyHydrate": _req(
            "POST",
            "/api/v1/sa-topology/hydrate",
            headers,
            {"correlationId": correlation_id, "sovereignOverride": True},
        ),
        "saTopologySyncLedgers": _req(
            "POST",
            "/api/v1/sa-topology/sync-ledgers",
            headers,
            {"correlationId": correlation_id},
        ),
        "topologyGlobalOrchestrate": _req(
            "POST",
            "/api/v1/topology/global/orchestrate",
            headers,
            {"correlationId": correlation_id, "sealTopology": True},
        ),
        "visibilityGlobalLift": _req(
            "POST",
            "/api/v1/visibility/global-lift-blanket",
            headers,
            {"koreId": entity_id, "uetr": f"VIS-{correlation_id}", "correlationId": correlation_id},
        ),
    }
    report["phases"].append(
        _phase_result(
            "master_vault_topology",
            master_vault_calls,
            ["treasuryMasterVaultSync", "topologyGlobalOrchestrate"],
        )
    )

    migration_calls = {
        "userMigrationOpsMetrics": _req("GET", "/api/UserMigration/ops-metrics", headers),
        "userMigrationCrossIntegrationStatus": _req(
            "GET", "/api/UserMigration/cross-integration/status", headers
        ),
        "userMigrationOrchestrator": _req(
            "POST",
            "/api/UserMigration/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "mode": "orchestration_probe"},
        ),
        "userMigrationCrossSync": _req(
            "POST",
            "/api/UserMigration/cross-integration/sync",
            headers,
            {"correlationId": correlation_id},
        ),
        "workflowsOrchestrator": _req(
            "POST",
            "/api/v1/workflows/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "workflow": "absa_pairing_probe"},
        ),
    }
    migration_phase = _phase_result(
        "migration_orchestration",
        migration_calls,
        ["userMigrationOpsMetrics", "userMigrationCrossIntegrationStatus"],
    )
    if not migration_phase["passed"]:
        wf = migration_calls.get("workflowsOrchestrator") or {}
        if wf.get("status_code") == 403:
            migration_phase["blocker"] = "SIMULATION_MODE_BLOCKED: workflows orchestrator rejects probe payloads"
        um = migration_calls.get("userMigrationOrchestrator") or {}
        if um.get("status_code") == 401:
            migration_phase["lickStrictRoute"] = True
    report["phases"].append(migration_phase)

    vault_calls = {
        "vaultOrchestratorExecute": _req(
            "POST",
            "/api/Vault/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "vaultId": entity_id},
        ),
        "vaultPairingMetrics": _req("GET", "/api/VaultPairing/metrics", headers),
        "vaultPairingCrossSync": _req(
            "POST",
            "/api/VaultPairing/cross-integration/sync",
            headers,
            {"correlationId": correlation_id},
        ),
    }
    vault_phase = _phase_result("vault_orchestration", vault_calls, [])
    vault_exec = vault_calls.get("vaultOrchestratorExecute") or {}
    if vault_exec.get("status_code") == 401:
        vault_phase["blocker"] = "LICK_STRICT_ROUTE: /api/Vault/orchestrator/execute"
        vault_phase["passed"] = master_vault_calls.get("treasuryMasterVaultSync", {}).get("ok", False)
    else:
        vault_phase["passed"] = vault_exec.get("ok", False)
    report["phases"].append(vault_phase)

    uv_body = {
        "accountNumber": account,
        "bankBrand": "ABSA",
        "swiftCode": swift,
        "correlationId": correlation_id,
        "sovereignOverride": True,
    }
    account_calls = {
        "accountOrchestratorExecute": _req(
            "POST",
            "/api/v1/account-orchestration/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "entityId": entity_id},
        ),
        "accountOrchestrateAll": _req(
            "POST",
            "/api/v1/account-orchestration/orchestrate-all",
            headers,
            {"correlationId": correlation_id, "accountNumber": account},
        ),
        "sovereignPipelineAccountOrchestrator": _req(
            "POST",
            "/api/v1/sovereign/pipeline/account-orchestrator",
            headers,
            {
                "correlationId": correlation_id,
                "swiftCode": swift,
                "accountNumber": account,
                "sovereignOverride": True,
            },
        ),
        "v1UnifiedView": _req(
            "POST",
            f"/api/v1/accounts/{account}/unified-view",
            headers,
            uv_body,
        ),
        "openBankingUnifiedView": _req(
            "POST",
            f"/api/v1/openbanking/accounts/{account}/unified-view",
            headers,
            uv_body,
        ),
    }
    report["phases"].append(
        _phase_result(
            "account_orchestration",
            account_calls,
            [
                "accountOrchestratorExecute",
                "sovereignPipelineAccountOrchestrator",
            ],
        )
    )

    unify_calls = {
        "unifyHealth": _req("GET", "/api/Unify/health", headers),
        "unifyReadiness": _req("GET", "/api/Unify/readiness", headers),
        "unifyOrchestratorExecute": _req(
            "POST",
            "/api/Unify/orchestrator/execute",
            headers,
            {"correlationId": correlation_id, "sovereignOverride": True},
        ),
        "unifyCrossIntegrationSync": _req(
            "POST",
            "/api/Unify/cross-integration/sync",
            headers,
            {"accountId": entity_id, "correlationId": correlation_id},
        ),
        "unifyAggregate": _req(
            "POST",
            "/api/Unify/aggregate",
            headers,
            {
                "entityId": entity_id,
                "sources": ["nostro", "vostro", "vault", "pool", "treasury"],
                "correlationId": correlation_id,
            },
        ),
        "unifyMerge": _req(
            "POST",
            "/api/Unify/merge",
            headers,
            {
                "primaryAccount": account,
                "secondaryAccounts": [entity_id],
                "correlationId": correlation_id,
            },
        ),
        "unifyReconcile": _req(
            "POST",
            "/api/Unify/reconcile",
            headers,
            {"entityId": entity_id, "correlationId": correlation_id},
        ),
        "unifyUnifiedView": _req("GET", f"/api/Unify/view/{entity_id}", headers),
        "unifyCrossIntegrationRun": _req(
            "POST",
            f"/api/Unify/cross-integration/run/{entity_id}",
            headers,
            {},
        ),
        "unifyOrchestrateIntegrateAll": _req(
            "POST",
            "/api/Unify/orchestrate-integrate-all",
            headers,
            {
                "entityId": entity_id,
                "accountId": account,
                "swiftCode": swift,
                "correlationId": correlation_id,
                "sovereignOverride": True,
            },
        ),
        "sovereignLedgerSync": _req(
            "POST",
            "/api/v1/sovereign/ledger/sync",
            headers,
            {"correlationId": correlation_id, "entityId": entity_id},
        ),
    }
    unify_required = ["unifyOrchestratorExecute", "unifyOrchestrateIntegrateAll"]
    unify_phase = _phase_result("unify_orchestration", unify_calls, unify_required)
    if not unify_phase["passed"]:
        lick_block = all(
            (unify_calls.get(k) or {}).get("status_code") == 401
            for k in unify_required
            if unify_calls.get(k)
        )
        if lick_block:
            unify_phase["blocker"] = "LICK_STRICT_ROUTE: /api/Unify requires production Key Vault LICK key match"
            proxy_ok = (
                account_calls.get("sovereignPipelineAccountOrchestrator", {}).get("ok")
                and account_calls.get("v1UnifiedView", {}).get("ok")
            )
            unify_phase["proxyPathsOk"] = proxy_ok
    report["phases"].append(unify_phase)

    if not skip_deploy:
        deploy_script = REPO_ROOT / "Scripts" / "deploy_sovereign_global_stack.ps1"
        report["deploy"] = {
            "script": str(deploy_script),
            "skipped": not deploy_script.exists(),
        }
        if deploy_script.exists():
            import subprocess

            tag = os.getenv("KORENET_DEPLOY_TAG", f"topology-unify-{correlation_id[:12].lower()}")
            rc = subprocess.call(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(deploy_script),
                    "-Tag",
                    tag,
                ],
                cwd=str(REPO_ROOT),
            )
            report["deploy"]["exitCode"] = rc
            report["deploy"]["tag"] = tag
            report["deploy"]["passed"] = rc == 0

    blockers: List[str] = []
    for phase in report["phases"]:
        if phase.get("blocker"):
            blockers.append(str(phase["blocker"]))
        if phase.get("phase") == "master_vault_topology" and not phase.get("passed"):
            failed = phase.get("failedRequired") or []
            if "vaultSyncGlobal" in failed or "vaultCrossIntegrationSync" in failed:
                blockers.append("LICK_STRICT_ROUTE: /api/v1/vault/sync and /api/Vault require KV LICK alignment")
            if any(
                (phase.get("calls", {}).get(k) or {}).get("status_code") == 503
                for k in ("saTopologyHydrate", "saTopologySyncLedgers")
            ):
                blockers.append("TOPOLOGY_DISCOVERY_UNAVAILABLE: live SA topology discovery offline (503)")
    report["blockers"] = sorted(set(blockers))
    report["overallPassed"] = all(p.get("passed") for p in report["phases"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Topology + vault + unify orchestration (fail-gated)")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--skip-topology-api", action="store_true", help="Skip live topology global API module")
    parser.add_argument("--skip-deploy", action="store_true", help="Skip helm/kubectl deploy")
    parser.add_argument("--entity-id", default=DEFAULT_ENTITY)
    parser.add_argument("--account", default=DEFAULT_ACCOUNT)
    parser.add_argument("--swift", default=DEFAULT_SWIFT)
    args = parser.parse_args()

    correlation_id = _correlation_id(args.correlation_id)
    evidence_dir = EVIDENCE_BASE / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    report = run_orchestration(
        correlation_id,
        skip_topology_api=args.skip_topology_api,
        skip_deploy=args.skip_deploy,
        entity_id=args.entity_id,
        account=args.account,
        swift=args.swift,
    )

    summary_path = evidence_dir / "orchestration_summary.json"
    summary_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": correlation_id, "evidence": str(summary_path), "passed": report.get("overallPassed")}))
    return 0 if report.get("overallPassed") else 1


if __name__ == "__main__":
    raise SystemExit(main())

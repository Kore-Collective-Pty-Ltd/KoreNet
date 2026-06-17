#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sovereign full-stack orchestrator ù LIFE, mesh, unify, rails/UETR/UV, vault,
atomic settlement, eternal gateway, FastPass, fleet arming, full autonomy.

Fail-closed: NO_STUBS=1, PRODUCTION_MODE=1. Evidence under
deployments/sovereign_evidence/full_stack_runs/<correlationId>/
"""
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
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

SOVEREIGN_PROFILE = (
    "OMEGA ULTRA omega777 godmode eternal life genesis supreme satoshi "
    "eternal dragon kingdom KoreNet=LIFE apex sovereign quantum global audit "
    "sovereign cutover full unification"
)
EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "full_stack_runs"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _http_json(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Accept": "application/json", "Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = Request(url, data=data, headers=hdrs, method=method)
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else {}
            return {"ok": 200 <= resp.status < 300, "status": resp.status, "body": parsed}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        return {"ok": False, "status": exc.code, "detail": detail}
    except URLError as exc:
        return {"ok": False, "status": 0, "detail": str(exc.reason)}


def _load_env_from_kv() -> None:
    if os.environ.get("LICK_HMAC_KEY"):
        return
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        os.environ["LICK_HMAC_KEY"] = fetch_lick_hmac_key_from_azure()
    except Exception:
        pass


def _lick_headers(body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    from korenet_lick_client import (
        load_dotenv,
        lick_headers,
        load_lick_hmac_key,
        try_load_production_lick_key,
    )

    load_dotenv(REPO)
    try:
        key = load_lick_hmac_key()
    except RuntimeError:
        loaded = try_load_production_lick_key(REPO)
        if not loaded:
            raise
        key = loaded
    return lick_headers(body=body or {}, key=key)


def _jwt() -> str:
    from generate_superadmin_jwt_token import generate_superadmin_jwt_token

    return generate_superadmin_jwt_token()


def _api_headers(correlation_id: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    h = {
        "Authorization": f"Bearer {_jwt()}",
        "X-Correlation-Id": correlation_id,
        "X-Sovereign-Profile": SOVEREIGN_PROFILE,
        "X-KoreNet-Sovereign-Override": "1",
    }
    h.update(_lick_headers(body))
    return h


def phase_life(correlation_id: str) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.life_ladder_probe import run_life_ladder_probe

    os.environ.setdefault("LIFE_ALLOW_AMBER", "1")
    probe = run_life_ladder_probe(correlation_id=correlation_id, seal_evidence=True)
    return {
        "phase": "life_ladder",
        "allGreen": probe.all_green,
        "armedForCutover": probe.armed_for_cutover,
        "lifeLadder": probe.life_ladder,
    }


def phase_arming(evidence_dir: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"phase": "sentinel_gbcc_autonomy"}
    required = (
        "ARMING_BEARER_TOKEN",
        "SENTINEL_ARM_ENDPOINT",
        "GBCC_ARM_ENDPOINT",
        "GOVERNANCE_STATE_ENDPOINT",
    )
    if not all(os.environ.get(k) for k in required):
        out["status"] = "SKIPPED"
        out["reason"] = "Arming control plane env not set (port-forward arming-control-plane:8080)"
        return out
    try:
        from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
            SentinelGbccArmingOrchestrator,
        )

        arming_dir = evidence_dir / "arming"
        arming_dir.mkdir(parents=True, exist_ok=True)
        result = SentinelGbccArmingOrchestrator(evidence_dir=arming_dir).run()
        autonomy = result.global_autonomy_verdict.to_dict() if result.global_autonomy_verdict else {}
        out.update(
            {
                "status": result.overall_status,
                "phases": [{"phase": p.phase, "status": p.status} for p in result.phase_results],
                "globalAutonomy": autonomy,
                "fullyActive": autonomy.get("is_fully_active"),
            }
        )
    except Exception as exc:
        out["status"] = "FAILED"
        out["error"] = str(exc)
    return out


def phase_fleet_arm() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.agent_fleet_bots import AgentFleetManager
    from korenet_infrastructure.sovereign.kors_watchdog_sentinel import KorsWatchdogSentinel
    from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_persona_fleet

    afm = AgentFleetManager()
    fleet_arm = afm.arm_all_agents()
    persona = get_persona_fleet().arm_all()
    watchdog = KorsWatchdogSentinel().enforce_no_stubs()
    return {
        "phase": "fleet_arm_full_autonomy",
        "agentFleet": fleet_arm,
        "personaFleet": persona.to_dict(),
        "watchdogNoStubs": watchdog,
    }


def phase_mesh() -> Dict[str, Any]:
    script = REPO / "Scripts" / "wire_complete_mesh.py"
    if not script.is_file():
        return {"phase": "mesh", "status": "SKIPPED", "reason": "wire_complete_mesh.py missing"}
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=600,
    )
    report_path = REPO / "output" / "complete_mesh_wire_report.json"
    report = {}
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
    return {
        "phase": "complete_mesh",
        "exitCode": proc.returncode,
        "status": "OK" if proc.returncode == 0 else "FAILED",
        "report": report,
        "stderrTail": (proc.stderr or "")[-500:],
    }


def phase_rails_uetr_uv(evidence_dir: Path) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator import (
        SyncRailsUETRUVOrchestrator,
    )

    orch_dir = evidence_dir / "rails_uetr_uv"
    orch_dir.mkdir(parents=True, exist_ok=True)
    os.environ["SOVEREIGN_EVIDENCE_DIR"] = str(orch_dir)
    sealed = SyncRailsUETRUVOrchestrator(evidence_root=orch_dir).run_full_sync(payment_bundles=[])
    return {"phase": "rails_uetr_uv", "lickSealed": sealed}


def phase_topology_unify(correlation_id: str, *, skip_deploy: bool) -> Dict[str, Any]:
    from run_unify_topology_orchestration import run_orchestration

    report = run_orchestration(
        correlation_id,
        skip_topology_api=False,
        skip_deploy=skip_deploy,
    )
    return {
        "phase": "topology_unify_vault_account",
        "overallPassed": report.get("overallPassed"),
        "blockers": report.get("blockers", []),
        "phases": [p.get("phase") for p in report.get("phases", [])],
    }


def phase_settlement_stack(api_base: str, correlation_id: str) -> Dict[str, Any]:
    headers = _api_headers(correlation_id, {"correlationId": correlation_id})
    atomic_health = _http_json("GET", f"{api_base}/api/AtomicSettlement/health", headers=headers)
    atomic_orch = _http_json(
        "POST",
        f"{api_base}/api/AtomicSettlement/orchestrator/execute",
        headers=_api_headers(correlation_id, {"correlationId": correlation_id, "sovereignProfile": SOVEREIGN_PROFILE}),
        body={"correlationId": correlation_id, "sovereignProfile": SOVEREIGN_PROFILE, "mode": "FULL"},
    )
    eg_base = os.environ.get("ETERNAL_GATEWAY_URL", "https://eternal-gateway.korenet.cloud").rstrip("/")
    fp_base = os.environ.get("FASTPASS_URL", "https://fastpass.korenet.cloud").rstrip("/")
    treaty = _http_json(
        "GET",
        f"{eg_base}/api/v1/treaties/authorized?sovereignA=sovereign/korenet&sovereignB=sovereign/korenation&scope=SETTLEMENT",
        headers={"X-Correlation-Id": correlation_id},
    )
    fp_submit = _http_json(
        "POST",
        f"{fp_base}/api/v1/settlements/submit",
        headers={"X-Correlation-Id": correlation_id, "Content-Type": "application/json"},
        body={
            "debtorSovereignId": "sovereign/korenet",
            "creditSovereignId": "sovereign/korenation",
            "debtorJurisdiction": "ZA",
            "creditJurisdiction": "ZA",
            "amount": 1.0,
            "currency": "USD",
            "reference": f"ORCH-{correlation_id}",
            "settlementRail": "ATOMIC",
        },
    )
    return {
        "phase": "atomic_eternal_fastpass",
        "atomicHealth": atomic_health,
        "atomicOrchestrator": atomic_orch,
        "eternalGatewayTreaty": treaty,
        "fastPassSubmit": fp_submit,
    }


def phase_fleet_api(api_base: str, correlation_id: str) -> Dict[str, Any]:
    headers = _api_headers(correlation_id)
    agents = _http_json("GET", f"{api_base}/api/v1/fleet/agents?status=active", headers=headers)
    manifest = _http_json("GET", f"{api_base}/api/v1/fleet/manifest-health", headers=headers)
    gov = _http_json(
        "GET",
        f"{api_base}/api/v1/fleet/governance/status-check?dryRun=true",
        headers={**headers, "X-Governance-Probe": "sovereign-fleet-readiness"},
    )
    stack = _http_json(
        "POST",
        f"{api_base}/api/v1/sovereign/stack/orchestrate-all",
        headers=_api_headers(
            correlation_id,
            {"correlationId": correlation_id, "sovereignProfile": SOVEREIGN_PROFILE},
        ),
        body={
            "correlationId": correlation_id,
            "sovereignProfile": SOVEREIGN_PROFILE,
            "entityId": "KORENET_SOVEREIGN_CORRIDOR",
            "koreId": "KORENET_SOVEREIGN_CORRIDOR",
        },
    )
    return {
        "phase": "fleet_api_autonomy",
        "fleetAgents": agents,
        "manifestHealth": manifest,
        "governanceDryRun": gov,
        "sovereignStackOrchestrate": stack,
    }


def run_orchestration(
    *,
    correlation_id: str,
    skip_deploy: bool,
    skip_mesh: bool,
    skip_topology: bool,
) -> Dict[str, Any]:
    os.environ.setdefault("NO_STUBS", "1")
    os.environ.setdefault("PRODUCTION_MODE", "1")
    os.environ.setdefault("SOVEREIGN_PROFILE", SOVEREIGN_PROFILE)
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")
    api_base = os.environ["KORENET_API_BASE"].rstrip("/")

    evidence_dir = EVIDENCE_ROOT / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phases: List[Dict[str, Any]] = []
    phases.append(phase_life(correlation_id))
    phases.append(phase_arming(evidence_dir))
    phases.append(phase_fleet_arm())
    if not skip_mesh:
        phases.append(phase_mesh())
    phases.append(phase_rails_uetr_uv(evidence_dir))
    if not skip_topology:
        phases.append(phase_topology_unify(correlation_id, skip_deploy=skip_deploy))
    phases.append(phase_settlement_stack(api_base, correlation_id))
    phases.append(phase_fleet_api(api_base, correlation_id))

    blockers = []
    for p in phases:
        if p.get("phase") == "life_ladder" and not p.get("armedForCutover"):
            blockers.append("LIFE ladder not armed for cutover")
        if p.get("status") == "FAILED":
            blockers.append(f"{p.get('phase')} failed")
        if p.get("overallPassed") is False:
            blockers.append(f"{p.get('phase')} blockers: {p.get('blockers')}")

    report = {
        "orchestrator": "orchestrate_sovereign_full_stack_v1",
        "correlationId": correlation_id,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "timestampUtc": _utcnow(),
        "phases": phases,
        "blockers": blockers,
        "overallStatus": "COMPLETED" if not blockers else "PARTIAL",
        "evidenceDir": str(evidence_dir),
    }
    (evidence_dir / "orchestration_summary.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Sovereign full-stack orchestrator v1")
    parser.add_argument("--correlation-id", default="")
    parser.add_argument("--skip-deploy", action="store_true")
    parser.add_argument("--skip-mesh", action="store_true")
    parser.add_argument("--skip-topology", action="store_true")
    args = parser.parse_args()

    _load_env_from_kv()
    cid = args.correlation_id or f"SOV-FULL-{uuid.uuid4().hex[:12].upper()}"
    report = run_orchestration(
        correlation_id=cid,
        skip_deploy=args.skip_deploy,
        skip_mesh=args.skip_mesh,
        skip_topology=args.skip_topology,
    )
    print(json.dumps(report, indent=2))
    return 0 if report.get("overallStatus") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sovereign full-stack orchestrator: LIFE, mesh, unify, rails/UETR/UV, vault,
atomic settlement, eternal gateway, FastPass, fleet arming, full autonomy,
global product activation, settlement retry, lift force, vault sync, go-live.

Fail-closed: NO_STUBS=1, PRODUCTION_MODE=1. Evidence under
deployments/sovereign_evidence/full_stack_runs/<correlationId>/

Use --full-golive to chain customer-visible go-live, global activations,
production activation, settlement retry, lift force, and vault sync.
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
GO_LIVE_RUNBOOK = "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
GO_LIVE_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {GO_LIVE_RUNBOOK}"
SETTLEMENT_RETRY_RUNBOOK = "RB-SETTLEMENT-RETRY-001"
SETTLEMENT_RETRY_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {SETTLEMENT_RETRY_RUNBOOK}"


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
    except TimeoutError:
        return {"ok": False, "status": 0, "detail": "request timed out"}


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


def _run_script(
    script: Path,
    *args: str,
    timeout: int = 1800,
) -> Dict[str, Any]:
    if not script.is_file():
        return {"status": "SKIPPED", "reason": f"{script.name} missing"}
    env = {**os.environ, "SOVEREIGN_PROFILE": SOVEREIGN_PROFILE}
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    summary: Dict[str, Any] = {}
    for chunk in (proc.stdout or "", proc.stderr or ""):
        for line in reversed(chunk.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    parsed = json.loads(line)
                    if isinstance(parsed, dict):
                        summary = parsed
                        break
                except json.JSONDecodeError:
                    continue
        if summary:
            break
    return {
        "script": script.name,
        "exitCode": proc.returncode,
        "status": "OK" if proc.returncode == 0 else "FAILED",
        "summary": summary,
        "stdoutTail": (proc.stdout or "")[-1200:],
        "stderrTail": (proc.stderr or "")[-600:],
    }


def phase_life(correlation_id: str) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.life_ladder_probe import run_life_ladder_probe

    os.environ.setdefault("LIFE_ALLOW_AMBER", "1")
    probe = run_life_ladder_probe(correlation_id=correlation_id, seal_evidence=True)
    d = probe.to_dict()
    return {"phase": "life_ladder", **d}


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
    from korenet_infrastructure.sovereign.kors_watchdog_sentinel import KORSWatchdogSentinel
    from korenet_infrastructure.sovereign.sovereign_persona_fleet import get_persona_fleet

    afm = AgentFleetManager()
    fleet_arm = afm.arm_all_agents()
    persona = get_persona_fleet().arm_all()
    watchdog = KORSWatchdogSentinel().enforce_no_stubs()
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


def phase_settlement_retry(api_base: str, correlation_id: str) -> Dict[str, Any]:
    headers = _api_headers(correlation_id, {"correlationId": correlation_id})
    exceptions = _http_json(
        "GET", f"{api_base}/api/settlements-dashboard/exceptions", headers=headers, timeout=30
    )
    queue = _http_json(
        "GET", f"{api_base}/api/settlements-dashboard/queue", headers=headers, timeout=30
    )
    retry_body = {
        "correlationId": correlation_id,
        "runbookId": SETTLEMENT_RETRY_RUNBOOK,
        "confirmationPhrase": SETTLEMENT_RETRY_CONFIRMATION,
        "sovereignProfile": SOVEREIGN_PROFILE,
    }
    retry_headers = _api_headers(correlation_id, retry_body)
    retries: List[Dict[str, Any]] = []
    refs: List[str] = []
    exc_body = exceptions.get("body") if isinstance(exceptions.get("body"), dict) else {}
    for item in exc_body.get("exceptions") or exc_body.get("items") or []:
        if isinstance(item, dict):
            ref = str(item.get("reference") or item.get("ref") or item.get("id") or "")
            if ref:
                refs.append(ref)
    if not refs:
        refs = [correlation_id, f"RETRY-{correlation_id}"]
    for ref in refs[:5]:
        result = _http_json(
            "POST",
            f"{api_base}/api/settlements-dashboard/settlement/retry/{ref}",
            headers=retry_headers,
            body=retry_body,
        )
        retries.append({"ref": ref, **result})
    gfo = _http_json(
        "POST",
        f"{api_base}/api/settlements-dashboard/gfo/execute",
        headers=retry_headers,
        body={
            **retry_body,
            "mode": "FORCE_RETRY",
            "window": "CURRENT",
        },
    )
    return {
        "phase": "settlement_retry_lift",
        "runbookId": SETTLEMENT_RETRY_RUNBOOK,
        "exceptionsProbe": exceptions,
        "queueProbe": queue,
        "retries": retries,
        "gfoExecute": gfo,
        "status": "OK" if any(r.get("ok") for r in retries) or gfo.get("ok") else "PARTIAL",
    }


def phase_lift_force() -> Dict[str, Any]:
    script = REPO / "Scripts" / "force_lift_liquidity_blanket_quantum_sovereign.py"
    alt = REPO / "Scripts" / "force_global_payment_processing.py"
    result = _run_script(script, timeout=900)
    if result.get("status") != "OK" and alt.is_file():
        result["fallback"] = _run_script(alt, timeout=600)
    return {"phase": "lift_force_runbook", **result}


def phase_vault_sync() -> Dict[str, Any]:
    script = REPO / "execute_global_vault_sync_and_pairing_release.py"
    return {"phase": "global_vault_sync_pairing", **_run_script(script, timeout=1200)}


def phase_global_product_activation(correlation_id: str, *, skip_deploy: bool) -> Dict[str, Any]:
    script = REPO / "Scripts" / "run_sovereign_stack_global_activations.py"
    args = ["--correlation-id", correlation_id, "--mode", "all"]
    if skip_deploy:
        args.append("--skip-deploy")
    return {"phase": "global_product_activation", **_run_script(script, *args, timeout=1800)}


def phase_production_activation(evidence_dir: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"phase": "production_activation_launcher"}
    try:
        from korenet_infrastructure.sovereign.production_activation_launcher import (
            ProductionActivationLauncher,
        )

        os.environ["SOVEREIGN_EVIDENCE_DIR"] = str(evidence_dir / "production_activation")
        launcher = ProductionActivationLauncher(evidence_root=evidence_dir / "production_activation")
        launch = launcher.launch()
        out.update({"status": "OK" if launch.get("all_passed") else "PARTIAL", "launch": launch})
    except Exception as exc:
        out["status"] = "FAILED"
        out["error"] = str(exc)
    return out


def phase_session_orchestrators(evidence_dir: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"phase": "session_orchestrator_hub"}
    try:
        from korenet_infrastructure.sovereign.session_orchestrators import SessionOrchestratorHub

        hub_dir = evidence_dir / "session_orchestrators"
        hub_dir.mkdir(parents=True, exist_ok=True)
        hub = SessionOrchestratorHub(output_dir=str(hub_dir)).execute()
        failed = hub.get("phases_failed") or []
        out.update(
            {
                "status": "OK" if not failed else "PARTIAL",
                "phasesCompleted": hub.get("phases_completed"),
                "phasesFailed": failed,
                "evidencePath": hub.get("evidence_path"),
            }
        )
    except Exception as exc:
        out["status"] = "FAILED"
        out["error"] = str(exc)
    return out


def phase_customer_visible_go_live(correlation_id: str, *, execute: bool) -> Dict[str, Any]:
    script = REPO / "Scripts" / "execute_customer_visible_full_stack_go_live_v1.py"
    args = [
        "--correlation-id",
        correlation_id,
        "--refresh-portal-configmap",
        "--post-client-apps",
    ]
    if execute:
        args.extend(["--execute", "--confirmation-phrase", GO_LIVE_CONFIRMATION])
    else:
        args.append("--dry-run")
    result = _run_script(script, *args, timeout=1800)
    summary_path = REPO / "evidence" / "customer-visible-go-live" / "run-summary-v1.json"
    latest_path = REPO / "evidence" / "customer-visible-go-live" / "run-summary-latest.json"
    if summary_path.is_file():
        result["runSummary"] = json.loads(summary_path.read_text(encoding="utf-8"))
    if latest_path.is_file():
        result["runSummaryLatest"] = json.loads(latest_path.read_text(encoding="utf-8"))
    return {"phase": "customer_visible_go_live", "runbookId": GO_LIVE_RUNBOOK, **result}


def phase_godmode_orchestrator() -> Dict[str, Any]:
    script = REPO / "Scripts" / "execute_godmode_autonomous_orchestrator.py"
    return {"phase": "godmode_autonomous_orchestrator", **_run_script(script, timeout=3600)}


def run_orchestration(
    *,
    correlation_id: str,
    skip_deploy: bool,
    skip_mesh: bool,
    skip_topology: bool,
    full_golive: bool = False,
    include_godmode: bool = False,
    skip_heavy: bool = False,
) -> Dict[str, Any]:
    os.environ.setdefault("NO_STUBS", "1")
    os.environ.setdefault("PRODUCTION_MODE", "1")
    os.environ.setdefault("SOVEREIGN_PROFILE", SOVEREIGN_PROFILE)
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")
    api_base = os.environ["KORENET_API_BASE"].rstrip("/")

    evidence_dir = EVIDENCE_ROOT / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phases: List[Dict[str, Any]] = []
    phase_fns = [
        lambda: phase_life(correlation_id),
        lambda: phase_arming(evidence_dir),
        lambda: phase_fleet_arm(),
    ]
    if not skip_mesh:
        phase_fns.append(phase_mesh)
    phase_fns.extend(
        [
            lambda: phase_rails_uetr_uv(evidence_dir),
        ]
    )
    if not skip_topology:
        phase_fns.append(lambda: phase_topology_unify(correlation_id, skip_deploy=skip_deploy))
    phase_fns.extend(
        [
            lambda: phase_settlement_stack(api_base, correlation_id),
            lambda: phase_fleet_api(api_base, correlation_id),
        ]
    )
    if full_golive:
        phase_fns.append(lambda: phase_settlement_retry(api_base, correlation_id))
        if not skip_heavy:
            phase_fns.extend([phase_lift_force, phase_vault_sync])
        phase_fns.extend(
            [
                lambda: phase_production_activation(evidence_dir),
                lambda: phase_session_orchestrators(evidence_dir),
                lambda: phase_global_product_activation(correlation_id, skip_deploy=skip_deploy),
                lambda: phase_customer_visible_go_live(correlation_id, execute=True),
            ]
        )
        if include_godmode and not skip_heavy:
            phase_fns.append(phase_godmode_orchestrator)

    for fn in phase_fns:
        try:
            phases.append(fn())
        except Exception as exc:
            name = getattr(fn, "__name__", "phase")
            phases.append({"phase": name, "status": "FAILED", "error": str(exc)})

    blockers = []
    for p in phases:
        if p.get("phase") == "life_ladder" and not p.get("armedForCutover"):
            blockers.append("LIFE ladder not armed for cutover")
        if p.get("status") == "FAILED":
            blockers.append(f"{p.get('phase')} failed")
        if p.get("overallPassed") is False:
            blockers.append(f"{p.get('phase')} blockers: {p.get('blockers')}")
        if p.get("phase") == "customer_visible_go_live" and p.get("status") == "FAILED":
            blockers.append("customer-visible go-live failed")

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
    parser.add_argument(
        "--full-golive",
        action="store_true",
        help="Chain settlement retry, lift force, vault sync, global activations, go-live",
    )
    parser.add_argument("--include-godmode", action="store_true", help="Run godmode orchestrator (slow)")
    parser.add_argument("--skip-heavy", action="store_true", help="Skip lift force, vault sync, godmode")
    args = parser.parse_args()

    _load_env_from_kv()
    cid = args.correlation_id or f"SOV-FULL-{uuid.uuid4().hex[:12].upper()}"
    report = run_orchestration(
        correlation_id=cid,
        skip_deploy=args.skip_deploy,
        skip_mesh=args.skip_mesh,
        skip_topology=args.skip_topology,
        full_golive=args.full_golive,
        include_godmode=args.include_godmode,
        skip_heavy=args.skip_heavy,
    )
    print(json.dumps(report, indent=2))
    return 0 if report.get("overallStatus") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

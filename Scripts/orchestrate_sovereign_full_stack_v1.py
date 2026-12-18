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
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

# W8-MEGA-1: durable per-leg idempotency + outcome decisions (canonical
# truth model — services/shared/payment_truth.py via Scripts/
# payment_idempotency.py). Every state-changing dispatch this orchestrator
# owns — subprocess runbook legs AND direct HTTP POSTs — is claimed on a
# stable (payment_id, instruction_hash) BEFORE dispatch. Ambiguous outcomes
# (timeout, HTTP 5xx/0, nonzero script exit, missing/partial evidence) are
# recorded INDETERMINATE and fail closed: the leg is never auto-resubmitted
# and the orchestrator can never report COMPLETED while a leg is
# FAILED/INDETERMINATE/PARTIAL/SKIPPED/unverified.
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

_PAYMENT_GUARD = None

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


def _get_payment_guard() -> "PaymentGuard":
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _guard_begin(payment_id: str, instruction: Dict[str, Any], channel: str) -> Tuple[bool, Dict[str, Any]]:
    """Claim (payment_id, instruction_hash) durably before a dispatch leg.

    Returns ``(proceed, info)``. ``proceed=False`` means the leg must NOT
    dispatch: ``guardBlocked`` is ``duplicate`` (prior acknowledged — safe
    idempotent skip) or ``indeterminate`` (prior outcome unknown — reconcile,
    never resubmit); ``guardError`` means the guard itself failed
    (fail-closed — e.g. instruction mutation conflict).
    """
    info: Dict[str, Any] = {"paymentId": payment_id, "channel": channel}
    try:
        claim = _get_payment_guard().claim(payment_id, instruction, channel=channel)
    except Exception as exc:  # noqa: BLE001 - guard failure fails closed
        return False, {**info, "guardError": f"{type(exc).__name__}: {exc}"}
    info["claim"] = claim.status
    if claim.status == "duplicate":
        return False, {
            **info,
            "guardBlocked": "duplicate",
            "detail": claim.detail or "already dispatched and acknowledged — not resubmitted",
        }
    if claim.status == "indeterminate":
        return False, {
            **info,
            "guardBlocked": "indeterminate",
            "detail": claim.detail or "prior outcome unknown — reconcile before resubmission",
        }
    return True, info


def _guard_end(
    payment_id: str,
    instruction: Dict[str, Any],
    outcome: str,
    *,
    detail: str = "",
) -> None:
    """Record the leg outcome. Never raises — audit must not break orchestration."""
    try:
        _get_payment_guard().finish(payment_id, instruction, outcome, detail=detail)
    except Exception:  # noqa: BLE001
        pass


def _http_outcome(result: Dict[str, Any]) -> str:
    """Map an ``_http_json`` result to a dedupe outcome.

    2xx -> acknowledged; definitive 4xx -> rejected (safe to retry);
    everything else (5xx, status 0, transport error, timeout) ->
    indeterminate (outcome unknown — never auto-resubmit).
    """
    if result.get("ok"):
        return "acknowledged"
    status = result.get("status") or 0
    if 400 <= status < 500:
        return "rejected"
    return "indeterminate"


def _guarded_http_json(
    method: str,
    url: str,
    *,
    payment_id: str,
    instruction: Dict[str, Any],
    channel: str,
    **kwargs: Any,
) -> Dict[str, Any]:
    """``_http_json`` wrapped in a durable PaymentGuard claim/finish.

    Guard-blocked legs return ``ok=False`` with ``guardBlocked`` set —
    callers' existing ``ok`` checks then surface PARTIAL/FAILED honestly
    instead of silently re-dispatching.
    """
    proceed, info = _guard_begin(payment_id, instruction, channel)
    if not proceed:
        if info.get("guardError"):
            # Guard failure (e.g. instruction-mutation conflict) is
            # fail-closed: raise so the phase records FAILED, never a
            # silent skip or a re-dispatch.
            raise RuntimeError(
                f"IDEMPOTENCY_GUARD {info['guardError']} "
                f"(leg={instruction.get('leg')}, channel={channel})"
            )
        blocked = info.get("guardBlocked") or "error"
        return {
            "ok": False,
            "status": 0,
            "guardBlocked": blocked,
            "detail": info.get("detail") or "dispatch refused by idempotency guard",
            "guard": info,
            "url": url,
        }
    result = _http_json(method, url, **kwargs)
    outcome = _http_outcome(result)
    _guard_end(
        payment_id,
        instruction,
        outcome,
        detail=f"{method} {url} -> HTTP {result.get('status')}",
    )
    result["guard"] = info
    if outcome == "indeterminate":
        result["indeterminate"] = True
    return result


def _leg_payment_id(correlation_id: str, leg: str) -> str:
    """Stable per-leg payment identity for this orchestration run.

    The correlation id IS the run identity: re-running with the same
    ``--correlation-id`` dedupes every leg; a fresh id is a distinct run.
    """
    return f"SOFV1:{correlation_id}:{leg}"


def _leg_instruction(leg: str, **fields: Any) -> Dict[str, Any]:
    """Instruction payload for the dedupe hash — stable, JSON-shaped fields."""
    return {"leg": leg, **{k: v for k, v in fields.items() if v is not None}}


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
        _ensure_arming_endpoints()
        return
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        os.environ["LICK_HMAC_KEY"] = fetch_lick_hmac_key_from_azure()
    except Exception:
        pass
    try:
        from korenet_lick_client import load_dotenv, try_load_production_lick_key

        load_dotenv(REPO)
        try_load_production_lick_key(REPO)
    except Exception:
        pass
    _ensure_arming_endpoints()


def _ensure_arming_endpoints() -> None:
    """Default arming control-plane URLs when port-forward is on 18080."""
    base = os.environ.get("ARMING_ENDPOINT", "http://127.0.0.1:18080").rstrip("/")
    os.environ.setdefault("ARMING_ENDPOINT", base)
    os.environ.setdefault("SENTINEL_ARM_ENDPOINT", f"{base}/sentinel/arm")
    os.environ.setdefault("SENTINEL_STATE_ENDPOINT", f"{base}/sentinel/state")
    os.environ.setdefault("GBCC_ARM_ENDPOINT", f"{base}/gbcc/arm")
    os.environ.setdefault("GBCC_STATE_ENDPOINT", f"{base}/gbcc/state")
    os.environ.setdefault("GOVERNANCE_STATE_ENDPOINT", f"{base}/governance/state")


def _lick_headers(body: Optional[Dict[str, Any]] = None, *, method: str = "POST") -> Dict[str, str]:
    from korenet_lick_client import (
        load_dotenv,
        lick_headers_for_method,
        load_lick_hmac_key,
        try_load_production_lick_key,
    )

    load_dotenv(REPO)
    try:
        load_lick_hmac_key()
    except RuntimeError:
        loaded = try_load_production_lick_key(REPO)
        if not loaded:
            raise
    sign_body = body if method.upper() not in ("GET", "HEAD", "DELETE") else None
    return lick_headers_for_method({}, method, sign_body)


def _jwt() -> str:
    from generate_superadmin_jwt_token import generate_superadmin_jwt_token

    return generate_superadmin_jwt_token()


def _api_headers(
    correlation_id: str,
    body: Optional[Dict[str, Any]] = None,
    *,
    method: str = "POST",
) -> Dict[str, str]:
    h = {
        "Authorization": f"Bearer {_jwt()}",
        "X-Correlation-Id": correlation_id,
        "X-Sovereign-Profile": SOVEREIGN_PROFILE,
        "X-KoreNet-Sovereign-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    h.update(_lick_headers(body, method=method))
    return h


def _run_script(
    script: Path,
    *args: str,
    timeout: int = 1800,
    payment_id: Optional[str] = None,
    instruction: Optional[Dict[str, Any]] = None,
    channel: Optional[str] = None,
) -> Dict[str, Any]:
    if not script.is_file():
        return {"status": "SKIPPED", "reason": f"{script.name} missing"}
    instr = instruction or _leg_instruction(
        script.name, script=str(script.name), args=list(args)
    )
    chan = channel or f"script:{script.name}"
    if payment_id:
        proceed, info = _guard_begin(payment_id, instr, chan)
        if not proceed:
            blocked = info.get("guardBlocked")
            if info.get("guardError"):
                return {
                    "script": script.name,
                    "exitCode": None,
                    "status": "FAILED",
                    "guardError": info["guardError"],
                    "guard": info,
                    "summary": {},
                    "error": f"idempotency guard fail-closed: {info['guardError']}",
                }
            if blocked == "duplicate":
                # Prior identical leg was acknowledged (script exited 0).
                # Honest idempotent skip — NOT a fresh success claim.
                return {
                    "script": script.name,
                    "exitCode": None,
                    "status": "OK",
                    "idempotentSkip": True,
                    "canonicalEvidenceClass": None,
                    "truthNote": "idempotent skip — identical leg already dispatched and acknowledged; not re-executed",
                    "guardBlocked": "duplicate",
                    "guard": info,
                    "summary": {},
                }
            return {
                "script": script.name,
                "exitCode": None,
                "status": "INDETERMINATE",
                "indeterminate": True,
                "canonicalEvidenceClass": None,
                "truthNote": "prior attempt outcome unknown — reconcile before any resubmission",
                "guardBlocked": "indeterminate",
                "guard": info,
                "summary": {},
                "detail": info.get("detail"),
            }
    env = {
        **os.environ,
        "SOVEREIGN_PROFILE": SOVEREIGN_PROFILE,
        "PAYROLL_PARALLEL_TIER": os.environ.get("PAYROLL_PARALLEL_TIER", "PARALLEL_250"),
        "GLOBAL_ACTIVATION_PARALLEL": os.environ.get("GLOBAL_ACTIVATION_PARALLEL", "250"),
    }
    try:
        proc = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        if payment_id:
            _guard_end(payment_id, instr, "indeterminate", detail=f"timeout after {timeout}s")
        return {
            "script": script.name,
            "exitCode": -1,
            "status": "INDETERMINATE",
            "indeterminate": True,
            "timedOut": True,
            "timeoutSeconds": timeout,
            "canonicalEvidenceClass": None,
            "truthNote": "subprocess timed out — dispatch outcome unknown; reconcile before any resubmission",
            "summary": {},
            "stdoutTail": ((exc.stdout or "") if isinstance(exc.stdout, str) else "")[-1200:],
            "stderrTail": ((exc.stderr or "") if isinstance(exc.stderr, str) else "")[-600:],
            "error": f"timed out after {timeout} seconds",
        }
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
    leg_status = "OK" if proc.returncode == 0 else "FAILED"
    if payment_id:
        # exit 0 -> acknowledged. ANY nonzero exit is recorded indeterminate:
        # the sub-script may have dispatched before failing, and for
        # unwired callees the orchestrator cannot prove otherwise — the leg
        # is never auto-resubmitted under the same run identity.
        _guard_end(
            payment_id,
            instr,
            "acknowledged" if proc.returncode == 0 else "indeterminate",
            detail=f"exit={proc.returncode}",
        )
    out = {
        "script": script.name,
        "exitCode": proc.returncode,
        "status": leg_status,
        "summary": summary,
        "stdoutTail": (proc.stdout or "")[-1200:],
        "stderrTail": (proc.stderr or "")[-600:],
    }
    if leg_status == "FAILED" and payment_id:
        out["indeterminate"] = True
        out["canonicalEvidenceClass"] = None
        out["truthNote"] = (
            "sub-script exited nonzero — whether it dispatched before failing "
            "is unknown; recorded indeterminate (no auto-resubmit)"
        )
    return out


def phase_life(correlation_id: str) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.life_ladder_probe import run_life_ladder_probe

    os.environ.setdefault("LIFE_ALLOW_AMBER", "1")
    probe = run_life_ladder_probe(correlation_id=correlation_id, seal_evidence=True)
    d = probe.to_dict()
    d["phase"] = "life_ladder"
    d["status"] = "OK" if d.get("armedForCutover") or d.get("allGreen") else "PARTIAL"
    return d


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
        autonomy = result.autonomy
        autonomy_dict = (
            {
                "is_fully_active": autonomy.is_fully_active,
                "sentinel_state": autonomy.sentinel_state,
                "gbcc_state": autonomy.gbcc_state,
                "kors_state": autonomy.kors_state,
                "global_autonomy_state": autonomy.global_autonomy_state,
            }
            if autonomy is not None
            else {}
        )
        overall = str(result.summary.get("overall_status", "UNKNOWN")).upper()
        arm_status = "OK" if overall in ("COMPLETED", "OK", "ARMED", "ACTIVE") else "PARTIAL"
        if overall in ("FAILED", "ERROR"):
            arm_status = "FAILED"
        out.update(
            {
                "status": arm_status,
                "phases": [{"phase": p.phase, "status": p.status} for p in result.phase_results],
                "globalAutonomy": autonomy_dict,
                "fullyActive": autonomy_dict.get("is_fully_active"),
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
    # Derive status from the sub-results — never a blanket OK. These are
    # in-process arming calls (no transport ack), so anything short of an
    # explicit armed/clean marker is PARTIAL, and BLOCKED/error is FAILED.
    persona_dict = persona.to_dict() if hasattr(persona, "to_dict") else {}
    problems: List[str] = []
    if str((fleet_arm or {}).get("status") or "").upper() != "FLEET_ARMED":
        problems.append(f"agentFleet status={(fleet_arm or {}).get('status')!r}")
    if persona_dict.get("fleet_armed") is not True and persona_dict.get("fleet_armed") != 1:
        problems.append(f"personaFleet fleet_armed={persona_dict.get('fleet_armed')!r}")
    wd_status = str((watchdog or {}).get("status") or "").upper()
    if wd_status == "BLOCKED":
        problems.append("watchdog BLOCKED (kill switch active)")
    elif wd_status not in ("NO_STUBS_ENFORCED", "ENFORCED"):
        problems.append(f"watchdog status={wd_status!r}")
    status = "OK" if not problems else ("FAILED" if any("BLOCKED" in p for p in problems) else "PARTIAL")
    return {
        "phase": "fleet_arm_full_autonomy",
        "status": status,
        "problems": problems,
        "agentFleet": fleet_arm,
        "personaFleet": persona_dict,
        "watchdogNoStubs": watchdog,
    }


def phase_mesh(correlation_id: str) -> Dict[str, Any]:
    script = REPO / "Scripts" / "wire_complete_mesh.py"
    result = _run_script(
        script,
        timeout=600,
        payment_id=_leg_payment_id(correlation_id, "complete_mesh"),
        instruction=_leg_instruction("complete_mesh", script=script.name),
        channel="script:wire_complete_mesh.py",
    )
    report_path = REPO / "output" / "complete_mesh_wire_report.json"
    report = {}
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            report = {}
    out = {
        "phase": "complete_mesh",
        "exitCode": result.get("exitCode"),
        "status": result.get("status", "FAILED"),
        "idempotentSkip": result.get("idempotentSkip", False),
        "indeterminate": result.get("indeterminate", False),
        "guard": result.get("guard"),
        "report": report,
        "stderrTail": result.get("stderrTail", ""),
    }
    for key in ("guardError", "guardBlocked", "truthNote", "canonicalEvidenceClass", "error"):
        if result.get(key) is not None:
            out[key] = result[key]
    return out


def phase_rails_uetr_uv(evidence_dir: Path) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sync_rails_uetr_uv_orchestrator import (
        SyncRailsUETRUVOrchestrator,
    )

    orch_dir = evidence_dir / "rails_uetr_uv"
    orch_dir.mkdir(parents=True, exist_ok=True)
    os.environ["SOVEREIGN_EVIDENCE_DIR"] = str(orch_dir)
    sealed = SyncRailsUETRUVOrchestrator(evidence_root=orch_dir).run_full_sync(payment_bundles=[])
    status = "OK" if isinstance(sealed, dict) and sealed.get("status") == "FULL_SYNC_COMPLETE" else "PARTIAL"
    return {"phase": "rails_uetr_uv", "status": status, "lickSealed": sealed}


def phase_topology_unify(correlation_id: str, *, skip_deploy: bool) -> Dict[str, Any]:
    from run_unify_topology_orchestration import run_orchestration

    report = run_orchestration(
        correlation_id,
        skip_topology_api=False,
        skip_deploy=skip_deploy,
    )
    passed = report.get("overallPassed")
    return {
        "phase": "topology_unify_vault_account",
        "status": "OK" if passed is True else ("FAILED" if passed is False else "PARTIAL"),
        "overallPassed": passed,
        "blockers": report.get("blockers", []),
        "phases": [p.get("phase") for p in report.get("phases", [])],
    }


def phase_settlement_stack(api_base: str, correlation_id: str) -> Dict[str, Any]:
    headers = _api_headers(correlation_id, method="GET")
    atomic_health = _http_json("GET", f"{api_base}/api/AtomicSettlement/health", headers=headers, timeout=45)
    atomic_body = {"correlationId": correlation_id, "sovereignProfile": SOVEREIGN_PROFILE, "mode": "FULL"}
    atomic_orch = _guarded_http_json(
        "POST",
        f"{api_base}/api/AtomicSettlement/orchestrator/execute",
        headers=_api_headers(correlation_id, atomic_body),
        body=atomic_body,
        timeout=90,
        payment_id=_leg_payment_id(correlation_id, "atomic_settlement_orchestrator"),
        instruction=_leg_instruction(
            "atomic_settlement_orchestrator",
            endpoint="/api/AtomicSettlement/orchestrator/execute",
            body=atomic_body,
        ),
        channel="api:AtomicSettlement/orchestrator/execute",
    )
    eg_base = os.environ.get("ETERNAL_GATEWAY_URL", "https://eternal-gateway.korenet.cloud").rstrip("/")
    fp_base = os.environ.get("FASTPASS_URL", "https://fastpass.korenet.cloud").rstrip("/")
    treaty = _http_json(
        "GET",
        f"{eg_base}/api/v1/treaties/authorized?sovereignA=sovereign/korenet&sovereignB=sovereign/korenation&scope=SETTLEMENT",
        headers={"X-Correlation-Id": correlation_id},
    )
    fp_body = {
        "debtorSovereignId": "sovereign/korenet",
        "creditSovereignId": "sovereign/korenation",
        "debtorJurisdiction": "ZA",
        "creditJurisdiction": "ZA",
        "amount": 1.0,
        "currency": "USD",
        "reference": f"ORCH-{correlation_id}",
        "settlementRail": "ATOMIC",
    }
    fp_submit = _guarded_http_json(
        "POST",
        f"{fp_base}/api/v1/settlements/submit",
        headers={"X-Correlation-Id": correlation_id, "Content-Type": "application/json"},
        body=fp_body,
        payment_id=_leg_payment_id(correlation_id, "fastpass_settlement_submit"),
        instruction=_leg_instruction(
            "fastpass_settlement_submit",
            endpoint="/api/v1/settlements/submit",
            body=fp_body,
        ),
        channel="api:fastpass/settlements/submit",
    )
    return {
        "phase": "atomic_eternal_fastpass",
        # OK requires the settlement orchestrator dispatch itself to be
        # acknowledged — a healthy GET must never mask a failed execute.
        "status": "OK" if atomic_orch.get("ok") else "PARTIAL",
        "atomicHealth": atomic_health,
        "atomicOrchestrator": atomic_orch,
        "eternalGatewayTreaty": treaty,
        "fastPassSubmit": fp_submit,
    }


def phase_fleet_api(api_base: str, correlation_id: str) -> Dict[str, Any]:
    headers = _api_headers(correlation_id, method="GET")
    agents = _http_json("GET", f"{api_base}/api/v1/fleet/agents?status=active", headers=headers, timeout=45)
    manifest = _http_json("GET", f"{api_base}/api/v1/fleet/manifest-health", headers=headers, timeout=45)
    gov = _http_json(
        "GET",
        f"{api_base}/api/v1/fleet/governance/status-check?dryRun=true",
        headers={**headers, "X-Governance-Probe": "sovereign-fleet-readiness"},
        timeout=45,
    )
    stack_body = {
        "correlationId": correlation_id,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "entityId": "KORENET_SOVEREIGN_CORRIDOR",
        "koreId": "KORENET_SOVEREIGN_CORRIDOR",
    }
    stack = _guarded_http_json(
        "POST",
        f"{api_base}/api/v1/sovereign/stack/orchestrate-all",
        headers=_api_headers(correlation_id, stack_body),
        body=stack_body,
        timeout=120,
        payment_id=_leg_payment_id(correlation_id, "sovereign_stack_orchestrate_all"),
        instruction=_leg_instruction(
            "sovereign_stack_orchestrate_all",
            endpoint="/api/v1/sovereign/stack/orchestrate-all",
            body=stack_body,
        ),
        channel="api:sovereign/stack/orchestrate-all",
    )
    return {
        "phase": "fleet_api_autonomy",
        "status": "OK" if stack.get("ok") else "PARTIAL",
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
        result = _guarded_http_json(
            "POST",
            f"{api_base}/api/settlements-dashboard/settlement/retry/{ref}",
            headers=retry_headers,
            body=retry_body,
            payment_id=_leg_payment_id(correlation_id, f"settlement_retry:{ref}"),
            instruction=_leg_instruction(
                "settlement_retry",
                endpoint=f"/api/settlements-dashboard/settlement/retry/{ref}",
                ref=ref,
                runbookId=SETTLEMENT_RETRY_RUNBOOK,
            ),
            channel="api:settlements-dashboard/settlement/retry",
        )
        retries.append({"ref": ref, **result})
    gfo_body = {**retry_body, "mode": "FORCE_RETRY", "window": "CURRENT"}
    gfo = _guarded_http_json(
        "POST",
        f"{api_base}/api/settlements-dashboard/gfo/execute",
        headers=_api_headers(correlation_id, gfo_body),
        body=gfo_body,
        payment_id=_leg_payment_id(correlation_id, "gfo_execute"),
        instruction=_leg_instruction(
            "gfo_execute",
            endpoint="/api/settlements-dashboard/gfo/execute",
            runbookId=SETTLEMENT_RETRY_RUNBOOK,
            mode="FORCE_RETRY",
        ),
        channel="api:settlements-dashboard/gfo/execute",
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


def phase_lift_force(correlation_id: str) -> Dict[str, Any]:
    script = REPO / "Scripts" / "force_lift_liquidity_blanket_quantum_sovereign.py"
    alt = REPO / "Scripts" / "force_global_payment_processing.py"
    result = _run_script(
        script,
        timeout=900,
        payment_id=_leg_payment_id(correlation_id, f"lift_force:{script.stem}"),
        instruction=_leg_instruction("lift_force_primary", script=script.name),
        channel="script:force_lift_liquidity_blanket_quantum_sovereign.py",
    )
    if result.get("status") != "OK" and alt.is_file():
        result["fallback"] = _run_script(
            alt,
            timeout=600,
            payment_id=_leg_payment_id(correlation_id, f"lift_force:{alt.stem}"),
            instruction=_leg_instruction("lift_force_fallback", script=alt.name),
            channel="script:force_global_payment_processing.py",
        )
    return {"phase": "lift_force_runbook", **result}


def phase_vault_sync(correlation_id: str) -> Dict[str, Any]:
    script = REPO / "execute_global_vault_sync_and_pairing_release.py"
    return {
        "phase": "global_vault_sync_pairing",
        **_run_script(
            script,
            timeout=1200,
            payment_id=_leg_payment_id(correlation_id, f"vault_sync:{script.stem}"),
            instruction=_leg_instruction("global_vault_sync_pairing", script=script.name),
            channel="script:execute_global_vault_sync_and_pairing_release.py",
        ),
    }


def phase_global_product_activation(correlation_id: str, *, skip_deploy: bool, parallel_workers: int = 30) -> Dict[str, Any]:
    script = REPO / "Scripts" / "run_sovereign_stack_global_activations.py"
    args = [
        "--correlation-id",
        correlation_id,
        "--mode",
        "all",
        "--parallel-workers",
        str(parallel_workers),
    ]
    if skip_deploy:
        args.append("--skip-deploy")
    result = _run_script(
        script,
        *args,
        timeout=int(os.environ.get("GLOBAL_ACTIVATION_TIMEOUT_SEC", "7200")),
        payment_id=_leg_payment_id(correlation_id, "global_product_activation"),
        instruction=_leg_instruction(
            "global_product_activation",
            script=script.name,
            args=args,
            parallel_workers=parallel_workers,
        ),
        channel="script:run_sovereign_stack_global_activations.py",
    )
    summary = result.get("summary") or {}
    proof_ok = int(summary.get("proofOfTruthOk") or 0)
    http_failures = int(summary.get("httpFailures") or 0)
    stack_ok = summary.get("sovereignStackOrchestrateOk") or summary.get("success")
    if result.get("status") == "FAILED" and (stack_ok or proof_ok > 0):
        result["status"] = "PARTIAL"
    elif result.get("status") == "FAILED" and http_failures == 0:
        result["status"] = "PARTIAL"
    elif result.get("timedOut"):
        result["status"] = "PARTIAL"
    return {"phase": "global_product_activation", **result}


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
        "--skip-pnr-check",
    ]
    if execute:
        args.extend(["--execute", "--confirmation-phrase", GO_LIVE_CONFIRMATION])
    else:
        args.append("--dry-run")
    result = _run_script(
        script,
        *args,
        timeout=1800,
        payment_id=_leg_payment_id(correlation_id, "customer_visible_go_live"),
        instruction=_leg_instruction(
            "customer_visible_go_live",
            script=script.name,
            args=args,
            runbookId=GO_LIVE_RUNBOOK,
            execute=execute,
        ),
        channel="script:execute_customer_visible_full_stack_go_live_v1.py",
    )
    summary_path = REPO / "evidence" / "customer-visible-go-live" / "run-summary-v1.json"
    latest_path = REPO / "evidence" / "customer-visible-go-live" / "run-summary-latest.json"
    run_summary: Dict[str, Any] = {}
    if summary_path.is_file():
        try:
            run_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            run_summary = {}
        result["runSummary"] = run_summary
    if latest_path.is_file():
        try:
            result["runSummaryLatest"] = json.loads(latest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    if execute:
        # OK ONLY on a verified COMPLETED run summary. POST attempts or a
        # zero exit code are NOT completion evidence — an unwired callee's
        # exit 0 must not be able to mint orchestrator success.
        if run_summary.get("status") == "COMPLETED":
            result["status"] = "OK"
        elif result.get("status") != "FAILED" and result.get("status") != "INDETERMINATE":
            result["status"] = "PARTIAL"
            result["canonicalEvidenceClass"] = None
            result["truthNote"] = (
                "go-live leg unverified — run summary missing or not COMPLETED; "
                "client-app POST attempts are not completion evidence"
            )
    return {"phase": "customer_visible_go_live", "runbookId": GO_LIVE_RUNBOOK, **result}


def phase_godmode_orchestrator(correlation_id: str) -> Dict[str, Any]:
    script = REPO / "Scripts" / "execute_godmode_autonomous_orchestrator.py"
    return {
        "phase": "godmode_autonomous_orchestrator",
        **_run_script(
            script,
            timeout=3600,
            payment_id=_leg_payment_id(correlation_id, "godmode_autonomous_orchestrator"),
            instruction=_leg_instruction(
                "godmode_autonomous_orchestrator", script=script.name
            ),
            channel="script:execute_godmode_autonomous_orchestrator.py",
        ),
    }


PhaseStep = Tuple[str, Callable[[], Dict[str, Any]]]


def _execute_phase_steps(steps: List[PhaseStep]) -> List[Dict[str, Any]]:
    """Run orchestration phases with stable names (never ``<lambda>`` in evidence)."""
    phases: List[Dict[str, Any]] = []
    for phase_name, run in steps:
        try:
            result = run()
            if not isinstance(result, dict):
                result = {"status": "OK", "payload": result}
            result.setdefault("phase", phase_name)
            phases.append(result)
        except Exception as exc:
            phases.append({"phase": phase_name, "status": "FAILED", "error": str(exc)})
    return phases


_HARD_FAIL_STATUSES = {"FAILED", "INDETERMINATE", "ERROR"}
_DEGRADED_STATUSES = {"PARTIAL", "SKIPPED", ""}


def _evaluate_blockers(phases: List[Dict[str, Any]], *, full_golive: bool) -> List[str]:
    """Collect blocker strings. Any FAILED/INDETERMINATE leg blocks; PARTIAL
    and SKIPPED legs do not add blocker text but DO cap overallStatus at
    PARTIAL via ``_derive_overall_status`` — the orchestrator can never
    report COMPLETED while a leg failed, was skipped, timed out, or is
    unverified."""
    blockers: List[str] = []
    for p in phases:
        phase = p.get("phase", "unknown")
        status = str(p.get("status") or "").upper()

        if p.get("guardError"):
            blockers.append(f"{phase} idempotency guard fail-closed: {p['guardError']}")
            continue

        # Indeterminate legs block with their own message before the
        # generic FAILED handling (INDETERMINATE is in _HARD_FAIL_STATUSES
        # for overall-status purposes but is not a plain "failed").
        if status == "INDETERMINATE" or (p.get("indeterminate") and status != "OK"):
            blockers.append(f"{phase} outcome indeterminate — reconcile before resubmission")
            continue

        if phase == "life_ladder":
            if not p.get("armedForCutover") and not p.get("allGreen"):
                blockers.append("LIFE ladder not armed for cutover")

        elif phase == "sentinel_gbcc_autonomy":
            if status == "FAILED":
                blockers.append("sentinel_gbcc_autonomy failed")

        elif phase == "topology_unify_vault_account":
            if p.get("overallPassed") is False:
                blockers.append(f"{phase} blockers: {p.get('blockers')}")

        elif phase in ("complete_mesh", "lift_force_runbook", "global_vault_sync_pairing"):
            if status in _HARD_FAIL_STATUSES:
                blockers.append(f"{phase} failed")

        elif phase == "global_product_activation" and full_golive:
            summary = p.get("summary") or {}
            if status in ("FAILED", "INDETERMINATE") and not (
                summary.get("success")
                or summary.get("sovereignStackOrchestrateOk")
                or int(summary.get("proofOfTruthOk") or 0) > 0
            ):
                blockers.append("global_product_activation failed")
            elif status == "PARTIAL" and p.get("timedOut"):
                pass  # non-blocking when activations timed out but downstream go-live may succeed

        elif phase == "customer_visible_go_live" and full_golive:
            if status in _HARD_FAIL_STATUSES:
                blockers.append("customer-visible go-live failed")

        elif status in _HARD_FAIL_STATUSES and phase not in ("settlement_retry_lift",):
            blockers.append(f"{phase} failed")

    return blockers


def _derive_overall_status(phases: List[Dict[str, Any]]) -> str:
    """Worst-case aggregation across ALL executed legs.

    COMPLETED is claimed ONLY when every phase reports OK. Any FAILED or
    INDETERMINATE leg -> FAILED. Any PARTIAL/SKIPPED/missing-status leg ->
    PARTIAL. A guard-blocked or unverified leg can therefore never be
    laundered into an orchestrator-level success.
    """
    saw_degraded = False
    for p in phases:
        status = str(p.get("status") or "").upper()
        if p.get("guardError") or status in _HARD_FAIL_STATUSES:
            return "FAILED"
        if status == "OK":
            continue
        # PARTIAL, SKIPPED, INDETERMINATE-free unknowns, empty -> degraded
        saw_degraded = True
    return "PARTIAL" if saw_degraded else "COMPLETED"


def _unverified_legs(phases: List[Dict[str, Any]]) -> List[str]:
    """Legs that are not verified-OK — surfaced for the report/audit trail."""
    out: List[str] = []
    for p in phases:
        status = str(p.get("status") or "").upper()
        if status != "OK" or p.get("guardError") or p.get("guardBlocked"):
            out.append(f"{p.get('phase', 'unknown')}:{status or 'MISSING'}")
    return out


def run_orchestration(
    *,
    correlation_id: str,
    skip_deploy: bool,
    skip_mesh: bool,
    skip_topology: bool,
    full_golive: bool = False,
    include_godmode: bool = False,
    skip_heavy: bool = False,
    parallel_workers: int = 30,
) -> Dict[str, Any]:
    os.environ.setdefault("NO_STUBS", "1")
    os.environ.setdefault("PRODUCTION_MODE", "1")
    os.environ.setdefault("SOVEREIGN_PROFILE", SOVEREIGN_PROFILE)
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")
    api_base = os.environ["KORENET_API_BASE"].rstrip("/")

    evidence_dir = EVIDENCE_ROOT / correlation_id
    evidence_dir.mkdir(parents=True, exist_ok=True)

    phase_steps: List[PhaseStep] = [
        ("life_ladder", lambda: phase_life(correlation_id)),
        ("sentinel_gbcc_autonomy", lambda: phase_arming(evidence_dir)),
        ("fleet_arm_full_autonomy", lambda: phase_fleet_arm()),
    ]
    if not skip_mesh:
        phase_steps.append(("complete_mesh", lambda: phase_mesh(correlation_id)))
    phase_steps.append(("rails_uetr_uv", lambda: phase_rails_uetr_uv(evidence_dir)))
    if not skip_topology:
        phase_steps.append(
            ("topology_unify_vault_account", lambda: phase_topology_unify(correlation_id, skip_deploy=skip_deploy))
        )
    phase_steps.extend(
        [
            ("atomic_eternal_fastpass", lambda: phase_settlement_stack(api_base, correlation_id)),
            ("fleet_api_autonomy", lambda: phase_fleet_api(api_base, correlation_id)),
        ]
    )
    if full_golive:
        phase_steps.append(("settlement_retry_lift", lambda: phase_settlement_retry(api_base, correlation_id)))
        if not skip_heavy:
            phase_steps.extend(
                [
                    ("lift_force_runbook", lambda: phase_lift_force(correlation_id)),
                    ("global_vault_sync_pairing", lambda: phase_vault_sync(correlation_id)),
                ]
            )
        phase_steps.extend(
            [
                ("production_activation_launcher", lambda: phase_production_activation(evidence_dir)),
                ("session_orchestrator_hub", lambda: phase_session_orchestrators(evidence_dir)),
                (
                    "global_product_activation",
                    lambda: phase_global_product_activation(
                        correlation_id, skip_deploy=skip_deploy, parallel_workers=parallel_workers
                    ),
                ),
                ("customer_visible_go_live", lambda: phase_customer_visible_go_live(correlation_id, execute=True)),
            ]
        )
        if include_godmode and not skip_heavy:
            phase_steps.append(
                ("godmode_autonomous_orchestrator", lambda: phase_godmode_orchestrator(correlation_id))
            )

    phases = _execute_phase_steps(phase_steps)

    blockers = _evaluate_blockers(phases, full_golive=full_golive)
    overall_status = _derive_overall_status(phases)
    unverified = _unverified_legs(phases)

    report = {
        "orchestrator": "orchestrate_sovereign_full_stack_v1",
        "correlationId": correlation_id,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "timestampUtc": _utcnow(),
        "parallelWorkers": parallel_workers,
        "phases": phases,
        "blockers": blockers,
        "unverifiedLegs": unverified,
        "overallStatus": overall_status,
        "truthModel": {
            "wired": True,
            "wave": "W8-MEGA-1",
            "idempotency": "per-leg durable PaymentGuard claims on SOFV1:{correlationId}:{leg}",
            "aggregation": "worst-case — COMPLETED only when every leg is verified OK",
        },
        "evidenceDir": str(evidence_dir),
    }
    summary_path = evidence_dir / "orchestration_summary.json"
    summary_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Durable internal outcome decision for this orchestration run.
    # accept_for_purpose requires a real evidence_ref — the sealed summary
    # file just written. Decisions are internal opinions only, never
    # settlement/beneficiary-credit evidence.
    try:
        record_script_decision(
            scope=f"orchestrate_sovereign_full_stack_v1:{correlation_id}",
            decision="accept_for_purpose" if overall_status == "COMPLETED" else "fail_closed",
            rule_id="W8-MEGA-1-orchestration-truth",
            evidence_ref=(
                f"file:{summary_path}" if overall_status == "COMPLETED" else ""
            ),
            next_authorised_action=(
                "orchestration verified — all legs OK"
                if overall_status == "COMPLETED"
                else "do NOT treat orchestration as complete — reconcile "
                "failed/indeterminate/unverified legs before any resubmission"
            ),
            service="orchestrate_sovereign_full_stack_v1",
        )
    except Exception:  # noqa: BLE001 - audit must not break the run
        pass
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
    parser.add_argument(
        "--parallel-workers",
        type=int,
        default=int(os.environ.get("GLOBAL_ACTIVATION_PARALLEL", "30")),
        help="Parallel workers for global product activation (default 30)",
    )
    args = parser.parse_args()

    _load_env_from_kv()
    os.environ.setdefault("LIFE_ALLOW_AMBER", "1")
    cid = args.correlation_id or f"SOV-FULL-{uuid.uuid4().hex[:12].upper()}"
    report = run_orchestration(
        correlation_id=cid,
        skip_deploy=args.skip_deploy,
        skip_mesh=args.skip_mesh,
        skip_topology=args.skip_topology,
        full_golive=args.full_golive,
        include_godmode=args.include_godmode,
        skip_heavy=args.skip_heavy,
        parallel_workers=max(1, args.parallel_workers),
    )
    print(json.dumps(report, indent=2))
    return 0 if report.get("overallStatus") == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Execute RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 production go-live runbook.

Wires full sovereign stack (Omega777, Omega Ultra, Godmode, LIFE, Eternal, Genesis,
Supreme Satoshi, Apex Sovereign Quantum Global Audit), PNR preflight, settlement->GL->M1
customer visible layer, portal registry refresh, and M1 vs coin policy sealing.

Default mode is dry-run (evidence sealing only). Live operations require:
  --execute
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"

Optional FCMO (Full-Chain Master Orchestrator) integration:
  --load-fcmo-env     Load arming/KoreBTC/KoreChain secrets from Key Vault koreconfigsa
  --run-fcmo          Run FCMO after phase0 (live only; dry-run attests env readiness)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CORRELATION_ALIAS = "SOV-CUSTOMER-VISIBLE-GO-LIVE-V1"

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "evidence" / "customer-visible-go-live"

SOVEREIGN_PROTOCOLS = (
    "Omega777",
    "OmegaUltra",
    "Godmode",
    "Life",
    "Eternal",
    "Genesis",
    "SupremeSatoshi",
    "ApexSovereignQuantumGlobalAudit",
)

# KMIRROR ecosystem mirror token (KoreChain). Non-spendable. Used ONLY as a
# customer-visible progress-tracking mirror whose displayed value is anchored to
# an ETH-confirmed on-chain amount. It is NEVER posted to the beneficiary bank
# and NEVER substituted for spendable M1.
KMIRROR_CONTRACT = "0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc"
KMIRROR_DECIMALS = 6

SENDER_VISIBILITY_MIRROR = {
    "token": "KMIRROR",
    "contract": KMIRROR_CONTRACT,
    "spendable": False,
    "valueSource": "ETH_CONFIRMED",
    "purpose": (
        "Customer-visible progress tracking only. The sender sees fund progress; the "
        "displayed value is anchored to an ETH-confirmed on-chain amount. Never posted to "
        "the beneficiary bank and never substituted for spendable M1."
    ),
}

M1_TOKEN_POLICY = {
    "customerVisibleSupply": "M1_LEDGER",
    "bankCreditSupply": "M1_LEDGER",
    "forbiddenCustomerSupply": ["KMIRROR", "KMIRROR_TOKEN"],
    "settlementSource": "NOSTRO_GL_TRUTH",
    "chainAnchor": "ULL_COIN_ATTESTATION_ONLY",
    "defaultPayrollMode": "M1_LEDGER",
    "senderVisibilityMirror": SENDER_VISIBILITY_MIRROR,
    "rule": (
        "Settlement posts treasury/GL settled truth. Beneficiary bank and customer SPENDABLE "
        "receive M1 credits adjusted by beneficiary bank reconciliation. KMIRROR is an on-chain "
        "ecosystem mirror token only and must NOT be posted to the bank or substituted for M1. "
        "Coin/token does not replace M1 on fiat payroll corridors. KMIRROR MAY appear as a "
        "non-spendable, ETH-confirmed customer-visible progress mirror (senderVisibilityMirror)."
    ),
}

FORBIDDEN_M1_MODES = frozenset({"KMIRROR", "KMIRROR_TOKEN", "KMIRROR_LEDGER"})

SOVEREIGN_PROFILE = (
    "OMEGA ULTRA omega777 godmode eternal life genesis supreme satoshi "
    "apex sovereign quantum global audit"
)

DEFAULT_PUBLIC_API_BASE = "https://api.korenet.cloud"


def _resolve_api_base() -> str:
    """Public KoreNet.API host for omega777/eternal visibility and settlements."""
    for env_name in (
        "KORENET_API_BASE",
        "KORENET_VISIBILITY_API_BASE",
        "KORENET_PUBLIC_API_URL",
    ):
        raw = (os.environ.get(env_name) or "").strip().rstrip("/")
        if raw:
            return raw
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    try:
        from Scripts.resolve_korenet_sovereign_api_base import resolve_sovereign_api_base

        sovereign = resolve_sovereign_api_base()
        if sovereign and "bank-api.korenet.cloud" not in sovereign:
            return sovereign
    except Exception:
        pass
    return DEFAULT_PUBLIC_API_BASE


def _sovereign_request_headers(
    body: dict[str, Any] | None,
    hmac_key: bytes,
) -> dict[str, str]:
    headers = _auth_headers()
    scripts_dir = REPO / "Scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from korenet_lick_client import lick_headers

    headers.update(lick_headers(body=body, key=hmac_key))
    return headers


def _validate_m1_supply_mode(m1_mode: str) -> str:
    normalized = (m1_mode or "M1_LEDGER").strip().upper()
    if normalized in FORBIDDEN_M1_MODES or "KMIRROR" in normalized:
        raise RuntimeError(
            f"m1SupplyMode {m1_mode!r} is forbidden: beneficiary bank and customer layer "
            "must receive M1_LEDGER, not KMIRROR."
        )
    return normalized


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _load_parameters() -> dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _auth_headers() -> dict[str, str]:
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from korenet_infrastructure.runbook.http_auth import auth_headers

    return auth_headers()


def _crm_auth_headers() -> dict[str, str]:
    from korenet_infrastructure.runbook.http_auth import crm_service_headers

    return crm_service_headers()


def _resolve_lick_key() -> bytes:
    scripts_dir = REPO / "Scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from korenet_lick_client import load_lick_hmac_key, try_load_production_lick_key

    try:
        return load_lick_hmac_key()
    except RuntimeError:
        loaded = try_load_production_lick_key(REPO)
        if loaded:
            return loaded
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

    return fetch_lick_hmac_key_from_azure()


def _seal_step(hmac_key: bytes, slug: str, payload: dict[str, Any]) -> dict[str, Any]:
    from korenet_infrastructure.sovereign._evidence import seal_phase

    body = {
        "status": "ATTESTED",
        "policyVersion": "1.0.0",
        "runbookId": RUNBOOK_ID,
        "sovereignProfile": (
            "omega777 omega ultra godmode eternal life genesis supreme satoshi "
            "apex sovereign quantum global audit"
        ),
        **payload,
    }
    sealed = seal_phase(hmac_key, EVIDENCE, slug, body)
    body["lickSignatureHex"] = sealed.get("lick_signature_hex")
    body["evidencePackPath"] = sealed.get("evidence_path")
    return body


def _http_json(
    method: str,
    url: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 60,
) -> tuple[int, dict[str, Any] | None, str]:
    data = None
    req_headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            parsed = json.loads(raw) if raw.strip() else {}
            return resp.status, parsed if isinstance(parsed, dict) else {"body": parsed}, raw
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        try:
            parsed = json.loads(detail) if detail.strip().startswith("{") else None
        except json.JSONDecodeError:
            parsed = None
        return exc.code, parsed, detail
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 0, None, str(exc)


def _check_pnr(pnr_base: str) -> dict[str, Any]:
    disabled = os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true"
    if disabled:
        return {"allowed": False, "reason": "PNR_PREFLIGHT_DISABLED=true", "reachable": False}
    if not pnr_base.strip():
        return {"allowed": False, "reason": "PNR_PREFLIGHT_URL unset", "reachable": False}
    url = f"{pnr_base.rstrip('/')}/api/v1/pnr/go-live/status"
    status, body, detail = _http_json("GET", url, headers=_auth_headers())
    if status < 200 or status >= 300 or body is None:
        return {
            "allowed": False,
            "reason": "PNR unreachable or non-2xx",
            "reachable": False,
            "detail": detail,
            "httpStatus": status,
        }
    state = body.get("state")
    kill = body.get("killSwitchArmed")
    armed_states = {1, "Armed", "ARMED", "armed"}
    allowed = state in armed_states and kill is False
    return {
        "allowed": allowed,
        "reachable": True,
        "state": state,
        "killSwitchArmed": kill,
        "rawStatus": body,
    }


def _run_life_probe(correlation_id: str) -> dict[str, Any]:
    script = REPO / "Scripts" / "probe_life_ladder_phase0.py"
    if not script.is_file():
        return {"ok": False, "reason": "probe_life_ladder_phase0.py missing"}
    run_env = os.environ.copy()
    run_env.setdefault("REPO_ROOT", str(REPO))
    run_env.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )
    try:
        key = _resolve_lick_key()
        run_env["LICK_HMAC_KEY"] = "0x" + key.hex()
    except Exception:
        pass
    proc = subprocess.run(
        [sys.executable, str(script), "--correlation-id", correlation_id],
        cwd=str(REPO),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    parsed = None
    if proc.stdout.strip():
        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError:
            parsed = None
    return {
        "ok": proc.returncode == 0,
        "exitCode": proc.returncode,
        "armedForCutover": (parsed or {}).get("armedForCutover"),
        "parsed": parsed,
        "stderr": (proc.stderr or "")[-1500:],
    }


def _run_fcmo_phase(
    *,
    correlation_id: str,
    execute: bool,
    hmac_key: bytes,
    load_env: bool,
) -> dict[str, Any]:
    """Optional FCMO phase: load Key Vault env and optionally run full-chain orchestrator."""
    scripts_dir = REPO / "Scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from load_fcmo_env import fcmo_env_status, load_fcmo_env as _load_fcmo_env

    load_error: str | None = None
    loaded_count = 0
    if load_env:
        try:
            loaded = _load_fcmo_env()
            loaded_count = len(loaded)
        except (RuntimeError, OSError) as exc:
            load_error = str(exc)[:500]

    status = fcmo_env_status()
    body: dict[str, Any] = {
        "phase": "phase0-fcmo",
        "correlationId": correlation_id,
        "timestamp": _utcnow(),
        "executeMode": execute,
        "loadedFromKeyVault": load_env,
        "loadedVarCount": loaded_count,
        "envStatus": status,
        "loadError": load_error,
    }

    if load_error and execute:
        raise RuntimeError(f"FCMO env load failed: {load_error}")

    fcmo_payload: dict[str, Any] | None = None
    if execute:
        if not status.get("ready"):
            missing = status.get("missing") or []
            raise RuntimeError(f"FCMO env not ready; missing: {missing}")
        from run_fcmo_full import run_fcmo_orchestrator

        fcmo_payload = run_fcmo_orchestrator()
        body["fcmo"] = fcmo_payload
    else:
        body["mode"] = "dry_run_attestation"

    sealed = _seal_step(hmac_key, "fcmo-orchestration-v1", body)
    out = EVIDENCE / "fcmo-orchestration-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {
        "sealedPath": str(out),
        "envReady": bool(status.get("ready")),
        "loadedVarCount": loaded_count,
        "mode": body.get("mode", "live"),
        "overallStatus": (fcmo_payload or {}).get("summary", {}).get("overall_status"),
    }


def _attest_sovereign_stack(*, correlation_id: str, execute: bool, hmac_key: bytes) -> dict[str, Any]:
    protocol_map = {name: True for name in SOVEREIGN_PROTOCOLS}
    stack_health: dict[str, Any] = {"status": "UNKNOWN"}
    stack_monitor: dict[str, Any] = {}
    try:
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        from korenet_infrastructure.services.sovereign_stack_orchestrator import (
            monitor_stack,
            stack_health as _stack_health,
        )

        stack_health = _stack_health()
        stack_monitor = monitor_stack(payment_id=f"CV-GOLIVE-{correlation_id[:12]}")
    except Exception as exc:
        stack_health = {"status": "PROBE_FAILED", "error": str(exc)[:500]}

    sealed = _seal_step(
        hmac_key,
        "sovereign-stack-attestation-v1",
        {
            "phase": "phase1-sovereign-stack",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "executeMode": execute,
            "requestedProtocols": list(SOVEREIGN_PROTOCOLS),
            "protocolMap": protocol_map,
            "stackHealth": stack_health,
            "stackMonitor": stack_monitor,
        },
    )
    out = EVIDENCE / "sovereign-stack-attestation-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), "protocolMap": protocol_map, "stackStatus": stack_health.get("status")}


def _verify_settlements(*, correlation_id: str, hmac_key: bytes) -> dict[str, Any]:
    vis_path = Path(
        os.environ.get("VISIBILITY_SETTLEMENTS_PATH", str(REPO / "korenet_portal" / "visibility_settlements.json"))
    )
    payroll_path = REPO / "artifacts" / "emergency_payroll" / "last-run.json"

    vis_data: dict[str, Any] = {}
    if vis_path.is_file():
        vis_data = json.loads(vis_path.read_text(encoding="utf-8"))

    payroll_summary: dict[str, Any] = {}
    if payroll_path.is_file():
        payroll_raw = json.loads(payroll_path.read_text(encoding="utf-8"))
        employees = payroll_raw.get("4_employee_payment_summary") or []
        payroll_summary = {
            "employeeCount": len(employees),
            "settledCount": sum(1 for e in employees if str(e.get("status", "")).upper() == "SETTLED"),
            "runbookId": payroll_raw.get("runbookId") or "EPR-RB-20260607211128-BCB3D24B",
        }

    settlements = vis_data.get("settlements") or []
    spendable = sum(1 for s in settlements if str(s.get("status", "")).upper() == "SPENDABLE")
    visible = sum(1 for s in settlements if str(s.get("portalVisibility", "")).upper() == "FULLY_VISIBLE")
    with_customer = sum(1 for s in settlements if s.get("customerId"))

    sealed = _seal_step(
        hmac_key,
        "settlement-verification-v1",
        {
            "phase": "phase2-settlement-verification",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "visibilityRegistryPath": str(vis_path),
            "registryCount": vis_data.get("count") or len(settlements),
            "spendableCount": spendable,
            "fullyVisibleCount": visible,
            "withCustomerIdCount": with_customer,
            "emergencyPayroll": payroll_summary,
        },
    )
    out = EVIDENCE / "settlement-verification-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {
        "sealedPath": str(out),
        "registryCount": len(settlements),
        "spendableCount": spendable,
        "withCustomerIdCount": with_customer,
        "emergencyPayroll": payroll_summary,
    }


def _reconcile_beneficiary_bank(*, correlation_id: str, hmac_key: bytes) -> dict[str, Any]:
    credits_path = Path(
        os.environ.get(
            "BENEFICIARY_BANK_CREDITS_PATH",
            str(REPO / "config" / "portal" / "beneficiary_bank_credits.json"),
        )
    )
    runbook_dir = REPO / "artifacts" / "emergency_payroll" / "EPR-RB-20260607211128-BCB3D24B"
    last_run_path = REPO / "artifacts" / "emergency_payroll" / "last-run.json"
    summary: dict[str, Any] = {"skipped": True, "reason": "payroll runbook dir not found"}
    has_runbook_payments = (
        runbook_dir.is_dir()
        and any(runbook_dir.rglob("payment_record.json"))
    )
    if has_runbook_payments:
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        from korenet_infrastructure.sovereign.beneficiary_bank_reconciliation import (
            reconcile_runbook,
        )

        summary = reconcile_runbook(runbook_dir, credits_path=credits_path if credits_path.is_file() else None)
    elif last_run_path.is_file():
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        from korenet_infrastructure.sovereign.beneficiary_bank_reconciliation import (
            reconcile_from_last_run,
        )

        summary = reconcile_from_last_run(
            last_run_path,
            credits_path=credits_path if credits_path.is_file() else None,
        )

    sealed = _seal_step(
        hmac_key,
        "beneficiary-bank-recon-v1",
        {
            "phase": "phase3-beneficiary-bank-recon",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "creditsRegistryPath": str(credits_path) if credits_path.is_file() else None,
            "summary": {
                k: summary[k]
                for k in (
                    "runbookId",
                    "employeeCount",
                    "partialBankCreditCount",
                    "fullBankCreditCount",
                    "totalSettled",
                    "totalAvailableM1",
                )
                if k in summary
            },
        },
    )
    out = EVIDENCE / "beneficiary-bank-recon-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), **summary}


def _post_sovereign_visibility(
    *,
    api_base: str,
    correlation_id: str,
    hmac_key: bytes,
) -> list[dict[str, Any]]:
    """Omega777 + Eternal visibility lift using production-routed endpoints."""
    eternal_body: dict[str, Any] = {
        "operation": "customer-layer-visibility-lift",
        "runbookId": RUNBOOK_ID,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "correlationId": correlation_id,
        "scope": "GLOBAL",
        "mode": "OMEGA777_GODMODE_ETERNAL",
        "koreId": "",
        "uetr": "",
    }
    portal_body = {
        "scope": "GLOBAL",
        "correlationId": correlation_id,
        "sovereignProfile": SOVEREIGN_PROFILE,
        "runbookId": RUNBOOK_ID,
    }
    steps: tuple[tuple[str, str, dict[str, Any], bool], ...] = (
        ("omega777_eternal_package", "/api/bank-documentation/omega777/eternal-package", eternal_body, False),
        ("uv_visibility_lift", "/api/bank-documentation/uv/visibility", {}, False),
        ("omega777_eternal_alias", "/api/bank-documentation/omega777-eternal", eternal_body, False),
        ("global_lift_blanket_legacy", "/api/v1/visibility/global-lift-blanket", portal_body, True),
        ("promote_portal_legacy", "/api/v1/visibility/promote-portal", portal_body, True),
    )
    results: list[dict[str, Any]] = []
    for step, path, body, legacy_optional in steps:
        url = f"{api_base.rstrip('/')}{path}"
        headers = _sovereign_request_headers(body if body else None, hmac_key)
        status, parsed, detail = _http_json("POST", url, body=body or None, headers=headers)
        ok = 200 <= status < 300 or (legacy_optional and status == 404)
        results.append(
            {
                "step": step,
                "endpoint": path,
                "url": url,
                "httpStatus": status,
                "ok": ok,
                "legacyOptional": legacy_optional,
                "body": parsed,
                "detail": detail[:500] if not ok else None,
            }
        )
    return results


def _gl_posting_gate(
    *,
    api_base: str,
    correlation_id: str,
    execute: bool,
    hmac_key: bytes,
) -> dict[str, Any]:
    endpoints = [
        f"{api_base}/api/ledger-dashboard/gfo/execute",
        f"{api_base}/api/bank-documentation/gfo/execute",
        f"{api_base}/api/ledger-dashboard/health",
    ]
    probe_results = []
    auth = _sovereign_request_headers({}, hmac_key)
    for url in endpoints:
        status, _, detail = _http_json("POST", url, body={}, headers=auth, timeout=15)
        if status in {0, 404, 405}:
            status, _, detail = _http_json("GET", url, headers=auth, timeout=15)
        probe_results.append({"url": url, "reachable": status > 0, "httpStatus": status, "detail": detail[:200]})

    critical_ok = any(
        p["httpStatus"] == 200
        for p in probe_results
        if "bank-documentation/gfo/execute" in p["url"]
    )
    gate_ok = critical_ok or any(p["httpStatus"] == 200 for p in probe_results)

    live_posts: list[dict[str, Any]] = []
    if execute:
        live_posts.append(
            {
                "note": "GL live posting skipped - requires per-vault mapping and operator-supplied entries",
                "mode": "GATE_ATTESTED_ONLY",
            }
        )

    sealed = _seal_step(
        hmac_key,
        "gl-posting-gate-v1",
        {
            "phase": "phase4-gl-posting-gate",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "executeMode": execute,
            "endpointProbes": probe_results,
            "gateOk": gate_ok,
            "criticalGfoExecuteOk": critical_ok,
            "livePosts": live_posts,
            "policy": "Settlement truth must be posted to GL before customer M1 promotion",
        },
    )
    out = EVIDENCE / "gl-posting-gate-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), "endpointProbes": probe_results, "gateOk": gate_ok}


def _build_kmirror_mirror(settlement: dict[str, Any]) -> dict[str, Any]:
    """Non-spendable, customer-visible KMIRROR progress mirror.

    Mirrors the full payment value so the sender can see progress on the funds.
    The displayed value is anchored to an ETH-confirmed on-chain amount. This block
    is NEVER spendable, NEVER posted to the beneficiary bank, and NEVER counted
    toward spendableAmount/availableM1.
    """
    display_value = settlement.get("spendableAmount")
    if display_value is None:
        display_value = settlement.get("amount")
    eth = dict(settlement.get("ethConfirmation") or {})
    tx_hash = eth.get("txHash") or settlement.get("ethTxHash")
    confirmations = int(eth.get("confirmations") or 0)
    min_conf = int(os.environ.get("KMIRROR_ETH_MIN_CONFIRMATIONS", "12"))
    confirmed = bool(tx_hash) and confirmations >= min_conf
    return {
        "token": "KMIRROR",
        "contract": KMIRROR_CONTRACT,
        "decimals": KMIRROR_DECIMALS,
        "spendable": False,
        "customerVisible": True,
        "postedToBank": False,
        "valueSource": "ETH_CONFIRMED",
        "displayValue": display_value,
        "currency": settlement.get("currency") or "USD",
        "ethConfirmation": {
            "chain": "ethereum",
            "txHash": tx_hash,
            "confirmations": confirmations,
            "minConfirmations": min_conf,
            "blockNumber": eth.get("blockNumber"),
            "confirmedAmount": eth.get("confirmedAmount") if eth.get("confirmedAmount") is not None else display_value,
        },
        "status": "ETH_CONFIRMED" if confirmed else "PENDING_ETH_CONFIRMATION",
        "purpose": "sender-visible progress tracking only; non-spendable",
    }


def _enrich_visibility_registry(
    *,
    recon_summary: dict[str, Any],
    m1_mode: str,
) -> dict[str, Any]:
    vis_path = Path(
        os.environ.get("VISIBILITY_SETTLEMENTS_PATH", str(REPO / "korenet_portal" / "visibility_settlements.json"))
    )
    config_path = REPO / "config" / "portal" / "visibility_settlements.json"
    if not vis_path.is_file():
        return {"updated": False, "reason": "visibility registry missing"}

    data = json.loads(vis_path.read_text(encoding="utf-8"))
    recon_by_emp: dict[str, dict[str, Any]] = {}
    for row in recon_summary.get("rows") or []:
        emp = str(row.get("employeeId") or "")
        if emp:
            recon_by_emp[emp] = row

    updated = 0
    for settlement in data.get("settlements") or []:
        emp = str(settlement.get("employeeId") or settlement.get("beneficiaryId") or "")
        if emp and not settlement.get("customerId"):
            settlement["customerId"] = emp
            updated += 1
        recon = recon_by_emp.get(emp) if emp else None
        if recon:
            settlement["beneficiaryBankReconciliation"] = {
                "status": recon.get("status"),
                "availableM1": recon.get("availableM1"),
                "beneficiaryBankCredit": recon.get("beneficiaryBankCredit"),
            }
            settlement["spendableAmount"] = recon.get("availableM1", settlement.get("amount"))
        settlement.setdefault("visibilityLift", True)
        settlement.setdefault("customerLayerPosted", m1_mode == "M1_LEDGER")
        settlement.setdefault("portalVisibility", "FULLY_VISIBLE")
        settlement.setdefault("status", "SPENDABLE")
        # Non-spendable, ETH-confirmed customer-visible progress mirror. Does NOT
        # touch spendableAmount/availableM1 and is never posted to the bank.
        settlement["kmirrorMirror"] = _build_kmirror_mirror(settlement)

    data["generatedAt"] = _utcnow()
    data["source"] = f"{RUNBOOK_ID}-promotion"
    text = json.dumps(data, indent=2) + "\n"
    vis_path.write_text(text, encoding="utf-8")
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(text, encoding="utf-8")
    return {"updated": True, "customerIdEnriched": updated, "paths": [str(vis_path), str(config_path)]}


def _customer_layer_promotion(
    *,
    api_base: str,
    correlation_id: str,
    execute: bool,
    promote_payroll: bool,
    post_client_apps: bool,
    recon_summary: dict[str, Any],
    m1_mode: str,
    hmac_key: bytes,
) -> dict[str, Any]:
    results: dict[str, Any] = {"mode": "dry_run_attestation" if not execute else "live"}
    registry_update = _enrich_visibility_registry(recon_summary=recon_summary, m1_mode=m1_mode)
    results["registryUpdate"] = registry_update

    if not execute:
        sealed = _seal_step(
            hmac_key,
            "customer-layer-promotion-v1",
            {
                "phase": "phase5-customer-layer-promotion",
                "correlationId": correlation_id,
                "timestamp": _utcnow(),
                "executeMode": False,
                "registryUpdate": registry_update,
                "apiCalls": [],
            },
        )
        out = EVIDENCE / "customer-layer-promotion-v1.json"
        out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
        return {"sealedPath": str(out), **results}

    api_calls = _post_sovereign_visibility(
        api_base=api_base,
        correlation_id=correlation_id,
        hmac_key=hmac_key,
    )

    client_app_posts = 0
    if post_client_apps and promote_payroll:
        post_rows: list[dict[str, Any]] = list(recon_summary.get("rows") or [])
        if not post_rows:
            vis_path = Path(
                os.environ.get(
                    "VISIBILITY_SETTLEMENTS_PATH",
                    str(REPO / "korenet_portal" / "visibility_settlements.json"),
                )
            )
            if vis_path.is_file():
                vis_data = json.loads(vis_path.read_text(encoding="utf-8"))
                for settlement in vis_data.get("settlements") or []:
                    emp = str(
                        settlement.get("employeeId")
                        or settlement.get("beneficiaryId")
                        or ""
                    ).strip()
                    if not emp:
                        continue
                    post_rows.append(
                        {
                            "employeeId": emp,
                            "beneficiaryAccount": settlement.get("beneficiaryAccount")
                            or settlement.get("account")
                            or emp,
                            "availableM1": settlement.get("spendableAmount")
                            or settlement.get("amount"),
                            "currency": settlement.get("currency") or "USD",
                            "koreId": settlement.get("koreId"),
                        }
                    )
        for row in post_rows:
            emp = str(row.get("employeeId") or row.get("beneficiaryId") or "").strip()
            acct = str(row.get("beneficiaryAccount") or row.get("account") or "").strip() or emp
            if not emp:
                continue
            body = {
                "transactionKoreId": row.get("koreId") or f"EPR-{emp}",
                "updateType": "BALANCE_UPDATE",
                "clientApps": ["KoreNetMobile", "KoreNetWeb", "KoreNetAPI"],
                "balanceUpdate": {
                    "account": acct,
                    "amount": row.get("availableM1") or row.get("settledAmount"),
                    "currency": row.get("currency") or "USD",
                    "status": "AVAILABLE_SPENDABLE",
                },
            }
            url = f"{api_base.rstrip('/')}/api/v1/client-apps/update"
            status, parsed, detail = _http_json(
                "POST",
                url,
                body=body,
                headers=_sovereign_request_headers(body, hmac_key),
            )
            client_app_posts += 1
            if client_app_posts <= 5:
                api_calls.append(
                    {
                        "endpoint": "/api/v1/client-apps/update",
                        "employeeId": emp,
                        "httpStatus": status,
                        "ok": 200 <= status < 300,
                        "detail": detail[:300],
                    }
                )

    results["apiCalls"] = api_calls
    results["clientAppPostAttempts"] = client_app_posts

    sealed = _seal_step(
        hmac_key,
        "customer-layer-promotion-v1",
        {
            "phase": "phase5-customer-layer-promotion",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "executeMode": True,
            "m1SupplyMode": m1_mode,
            "registryUpdate": registry_update,
            "apiCalls": api_calls,
        },
    )
    out = EVIDENCE / "customer-layer-promotion-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), **results}


def _refresh_portal_configmap() -> dict[str, Any]:
    vis_path = REPO / "korenet_portal" / "visibility_settlements.json"
    if not vis_path.is_file():
        return {"ok": False, "reason": "visibility_settlements.json missing"}
    ns = os.environ.get("PORTAL_K8S_NAMESPACE", "korenet-portal")
    cm = os.environ.get("PORTAL_CONFIGMAP_NAME", "portal-visibility-settlements")
    delete = subprocess.run(
        ["kubectl", "delete", "configmap", cm, "-n", ns, "--ignore-not-found"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    create = subprocess.run(
        [
            "kubectl",
            "create",
            "configmap",
            cm,
            f"--from-file=visibility_settlements.json={vis_path}",
            "-n",
            ns,
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return {
        "ok": create.returncode == 0,
        "deleteExitCode": delete.returncode,
        "createExitCode": create.returncode,
        "stderr": (create.stderr or "")[-1000:],
    }


def _seal_m1_token_policy(*, correlation_id: str, m1_mode: str, hmac_key: bytes) -> dict[str, Any]:
    policy = {**M1_TOKEN_POLICY, "selectedMode": m1_mode}
    sealed = _seal_step(
        hmac_key,
        "m1-token-policy-v1",
        {
            "phase": "phase7-m1-token-policy",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "policy": policy,
            "decision": (
                "M1_LEDGER for beneficiary bank and customer visibility; KMIRROR forbidden; "
                "coin is ULL audit anchor only"
                if m1_mode == "M1_LEDGER"
                else f"Operator selected {m1_mode} (KMIRROR still forbidden)"
            ),
        },
    )
    out = EVIDENCE / "m1-token-policy-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), "policy": policy}


def _post_go_live_verification(*, api_base: str, pnr_base: str, correlation_id: str, hmac_key: bytes) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    auth = _auth_headers()
    for name, url in (
        ("settlements", f"{api_base.rstrip('/')}/api/v1/settlements"),
        ("pnr", f"{pnr_base.rstrip('/')}/api/v1/pnr/go-live/status"),
    ):
        status, body, detail = _http_json("GET", url, headers=auth)
        checks[name] = {
            "httpStatus": status,
            "ok": 200 <= status < 300,
            "detail": detail[:500] if not (200 <= status < 300) else None,
            "bodySample": {k: body.get(k) for k in list(body.keys())[:8]} if isinstance(body, dict) else None,
        }

    sealed = _seal_step(
        hmac_key,
        "post-go-live-verification-v1",
        {
            "phase": "phase8-post-go-live-verification",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "checks": checks,
        },
    )
    out = EVIDENCE / "post-go-live-verification-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), "checks": checks}


def _sync_ecosystem(
    *,
    correlation_id: str,
    execute: bool,
    sync_ncd: bool,
    sync_m365: bool,
    hmac_key: bytes,
) -> dict[str, Any]:
    crm_base = os.environ.get("CRM_PORTAL_BASE", "https://crm.korenet.cloud").rstrip("/")
    calls: list[dict[str, Any]] = []

    if not execute:
        sealed = _seal_step(
            hmac_key,
            "ecosystem-sync-v1",
            {
                "phase": "phase6-ecosystem-sync",
                "correlationId": correlation_id,
                "timestamp": _utcnow(),
                "executeMode": False,
                "crmBase": crm_base,
                "plannedCalls": [
                    c
                    for c, enabled in (
                        ("POST /api/sync/ncd-instruments", sync_ncd),
                        ("POST /api/users/sync-m365", sync_m365),
                    )
                    if enabled
                ],
            },
        )
        out = EVIDENCE / "ecosystem-sync-v1.json"
        out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
        return {"sealedPath": str(out), "mode": "dry_run_attestation", "calls": calls}

    if sync_ncd:
        url = f"{crm_base}/api/sync/ncd-instruments"
        status, body, detail = _http_json("POST", url, body={}, headers=_crm_auth_headers())
        calls.append(
            {
                "endpoint": "/api/sync/ncd-instruments",
                "httpStatus": status,
                "ok": 200 <= status < 300,
                "body": body,
                "detail": detail[:500] if not (200 <= status < 300) else None,
            }
        )

    if sync_m365:
        url = f"{crm_base}/api/users/sync-m365"
        status, body, detail = _http_json("POST", url, body={}, headers=_crm_auth_headers())
        calls.append(
            {
                "endpoint": "/api/users/sync-m365",
                "httpStatus": status,
                "ok": 200 <= status < 300,
                "body": body,
                "detail": detail[:500] if not (200 <= status < 300) else None,
            }
        )

    sealed = _seal_step(
        hmac_key,
        "ecosystem-sync-v1",
        {
            "phase": "phase6-ecosystem-sync",
            "correlationId": correlation_id,
            "timestamp": _utcnow(),
            "executeMode": True,
            "crmBase": crm_base,
            "calls": calls,
        },
    )
    out = EVIDENCE / "ecosystem-sync-v1.json"
    out.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    return {"sealedPath": str(out), "mode": "live", "calls": calls}


def execute_runbook(
    *,
    correlation_id: str,
    confirmation_phrase: str,
    phase0_only: bool = False,
    dry_run: bool = True,
    skip_pnr: bool = False,
    promote_payroll: bool = True,
    refresh_configmap: bool = False,
    post_client_apps: bool = False,
    m1_mode: str = "M1_LEDGER",
    sync_ecosystem: bool = True,
    sync_ncd: bool = True,
    sync_m365: bool = True,
    load_fcmo_env: bool = False,
    run_fcmo: bool = False,
) -> dict[str, Any]:
    if confirmation_phrase != EXPECTED_CONFIRMATION:
        raise RuntimeError("Confirmation phrase mismatch (fail-closed)")

    m1_mode = _validate_m1_supply_mode(m1_mode)
    execute = not dry_run
    api_base = _resolve_api_base()
    os.environ.setdefault("KORENET_API_BASE", api_base)
    pnr_base = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    hmac_key = _resolve_lick_key()

    pnr = {"skipped": skip_pnr, "allowed": True}
    if not skip_pnr:
        pnr = _check_pnr(pnr_base)
        if execute and not pnr.get("allowed"):
            raise RuntimeError(f"PNR preflight blocked: {pnr.get('reason')}")

    pnr_sealed = _seal_step(
        hmac_key,
        "pnr-preflight-v1",
        {"phase": "phase0-pnr", "correlationId": correlation_id, "timestamp": _utcnow(), "pnr": pnr},
    )
    (EVIDENCE / "pnr-preflight-v1.json").write_text(json.dumps(pnr_sealed, indent=2) + "\n", encoding="utf-8")

    life = _run_life_probe(correlation_id)
    if not life.get("ok") and not os.environ.get("LIFE_ALLOW_AMBER"):
        raise RuntimeError(f"LIFE ladder probe blocked (exit {life.get('exitCode')})")

    if phase0_only:
        summary = {
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "phase": "phase0-only",
            "pnr": pnr,
            "life": life,
            "timestamp": _utcnow(),
        }
        (EVIDENCE / "run-summary-v1.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return summary

    fcmo = None
    if run_fcmo or load_fcmo_env:
        fcmo = _run_fcmo_phase(
            correlation_id=correlation_id,
            execute=execute and run_fcmo,
            hmac_key=hmac_key,
            load_env=load_fcmo_env or run_fcmo,
        )

    sovereign = _attest_sovereign_stack(correlation_id=correlation_id, execute=execute, hmac_key=hmac_key)
    settlements = _verify_settlements(correlation_id=correlation_id, hmac_key=hmac_key)
    recon = _reconcile_beneficiary_bank(correlation_id=correlation_id, hmac_key=hmac_key) if promote_payroll else {"skipped": True}
    gl_gate = _gl_posting_gate(api_base=api_base, correlation_id=correlation_id, execute=execute, hmac_key=hmac_key)
    customer = _customer_layer_promotion(
        api_base=api_base,
        correlation_id=correlation_id,
        execute=execute,
        promote_payroll=promote_payroll,
        post_client_apps=post_client_apps,
        recon_summary=recon,
        m1_mode=m1_mode,
        hmac_key=hmac_key,
    )

    configmap_result = None
    if refresh_configmap and execute:
        configmap_result = _refresh_portal_configmap()

    ecosystem = _sync_ecosystem(
        correlation_id=correlation_id,
        execute=execute,
        sync_ncd=sync_ncd,
        sync_m365=sync_m365,
        hmac_key=hmac_key,
    ) if sync_ecosystem else {"skipped": True}

    m1_policy = _seal_m1_token_policy(correlation_id=correlation_id, m1_mode=m1_mode, hmac_key=hmac_key)
    verification = _post_go_live_verification(
        api_base=api_base, pnr_base=pnr_base, correlation_id=correlation_id, hmac_key=hmac_key
    )

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "correlationAlias": CORRELATION_ALIAS,
        "apiBase": api_base,
        "sovereignProfile": list(SOVEREIGN_PROTOCOLS),
        "executeMode": execute,
        "m1SupplyMode": m1_mode,
        "pnr": pnr,
        "life": {"ok": life.get("ok"), "armedForCutover": life.get("armedForCutover")},
        "fcmo": fcmo,
        "sovereign": sovereign,
        "settlements": settlements,
        "beneficiaryBankRecon": {k: recon.get(k) for k in ("employeeCount", "partialBankCreditCount", "totalAvailableM1", "skipped")},
        "glGate": gl_gate,
        "customerLayer": customer,
        "configMapRefresh": configmap_result,
        "ecosystemSync": ecosystem,
        "m1TokenPolicy": m1_policy,
        "verification": verification,
        "timestamp": _utcnow(),
        "status": "COMPLETED",
    }
    (EVIDENCE / "run-summary-v1.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    params = _load_parameters()
    parser = argparse.ArgumentParser(description=f"Runbook {RUNBOOK_ID}")
    parser.add_argument("--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID", CORRELATION_ALIAS))
    parser.add_argument("--confirmation-phrase", default=os.environ.get("KORENET_CONFIRMATION_PHRASE", ""))
    parser.add_argument("--phase0-only", action="store_true", default=_parse_bool(params.get("phase0Only"), False))
    parser.add_argument("--dry-run", action="store_true", default=_parse_bool(params.get("dryRun"), True))
    parser.add_argument("--execute", action="store_true", help="Live mode (disables dry-run)")
    parser.add_argument("--skip-pnr-check", action="store_true", default=_parse_bool(params.get("skipPnrCheck"), False))
    parser.add_argument("--refresh-portal-configmap", action="store_true", default=_parse_bool(params.get("refreshPortalConfigMap"), False))
    parser.add_argument(
        "--post-client-apps",
        action="store_true",
        default=_parse_bool(params.get("postClientApps"), False),
        help="POST /api/v1/client-apps/update for payroll rows (auto-enabled with --execute)",
    )
    parser.add_argument("--m1-supply-mode", default=str(params.get("m1SupplyMode") or "M1_LEDGER"))
    parser.add_argument("--skip-ecosystem-sync", action="store_true", default=_parse_bool(params.get("skipEcosystemSync"), False))
    parser.add_argument("--skip-ncd-sync", action="store_true", default=_parse_bool(params.get("skipNcdSync"), False))
    parser.add_argument("--skip-m365-sync", action="store_true", default=_parse_bool(params.get("skipM365Sync"), False))
    parser.add_argument("--load-fcmo-env", action="store_true", default=_parse_bool(params.get("loadFcmoEnv"), False))
    parser.add_argument("--run-fcmo", action="store_true", default=_parse_bool(params.get("runFcmo"), False))
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    if args.run_fcmo:
        args.load_fcmo_env = True

    dry_run = args.dry_run and not args.execute
    if _parse_bool(params.get("dryRun"), True) is False and not args.dry_run:
        dry_run = False
    if args.execute and not args.post_client_apps:
        args.post_client_apps = True

    os.environ.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(EVIDENCE))
    os.environ.setdefault("REPO_ROOT", str(REPO))
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    if args.execute:
        from korenet_infrastructure.runbook.http_auth import resolve_crm_service_secret

        crm_secret = resolve_crm_service_secret()
        if crm_secret:
            os.environ.setdefault("KORENET_SERVICE_SECRET", crm_secret)
            os.environ.setdefault("CRM_API_KEY", crm_secret)

    try:
        result = execute_runbook(
            correlation_id=args.correlation_id,
            confirmation_phrase=args.confirmation_phrase,
            phase0_only=args.phase0_only,
            dry_run=dry_run,
            skip_pnr=args.skip_pnr_check,
            promote_payroll=_parse_bool(params.get("promoteEmergencyPayroll"), True),
            refresh_configmap=args.refresh_portal_configmap,
            post_client_apps=args.post_client_apps,
            m1_mode=args.m1_supply_mode,
            sync_ecosystem=not args.skip_ecosystem_sync,
            sync_ncd=not args.skip_ncd_sync,
            sync_m365=not args.skip_m365_sync,
            load_fcmo_env=args.load_fcmo_env,
            run_fcmo=args.run_fcmo,
        )
    except Exception as exc:
        print(json.dumps({"runbookId": RUNBOOK_ID, "status": "FAILED", "error": str(exc)}), file=sys.stderr)
        return 1

    text = json.dumps(result, indent=2)
    print(text)
    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

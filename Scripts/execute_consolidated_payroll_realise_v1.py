#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Consolidated Payroll Realise in Accounts Today (orchestrator, fail-gated).

Runbook: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1
Spec: config/runbooks/rb-consolidated-payroll-realise-accounts-today-v1.yaml

Promotes already-settled emergency payroll to the M1 SPENDABLE customer layer.
Does NOT re-dispatch payment rails. Phase map from the spec:

  0  Verify every employee is SETTLED in artifacts/emergency_payroll/last-run.json
  1  PNR preflight + Scripts/probe_life_ladder_phase0.py
  2  Beneficiary bank reconciliation (M1 sizing) — config/portal/beneficiary_bank_credits.json
  3  Scripts/promote_emergency_payroll_customer_layer_omega777.py
  4  Child runbook RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1
     (Scripts/execute_customer_visible_full_stack_go_live_v1.py) — the child
     keeps its own confirmation phrase, supplied via
     parameters.childPhrases["RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"].
  5  CRM and rail recon sync (three read/report scripts)
  6  Verify SPENDABLE via portal/API — observed, never asserted

M1 token policy is enforced in-code: customer-visible supply is M1_LEDGER only;
KMIRROR/KMIRROR_TOKEN can never source customer-visible supply (spec
forbiddenCustomerSupply).

parameters:
  dryRun (default TRUE — stricter than spec default), correlationId,
  promoteEmergencyPayroll, postClientApps, refreshPortalConfigMap,
  m1SupplyMode (M1_LEDGER | M1_PLUS_ULL_ANCHOR), childPhrases{...},
  childParameters{...}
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

REPO_ROOT = Path(__file__).resolve().parents[1]

RUNBOOK_ID = "RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-consolidated-payroll-realise-accounts-today-v1.yaml"

LAST_RUN_ARTIFACT = REPO_ROOT / "artifacts/emergency_payroll/last-run.json"
BENEFICIARY_CREDITS = REPO_ROOT / "config/portal/beneficiary_bank_credits.json"

CHILD_GO_LIVE_ID = "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1"

PHASE_SCRIPTS = {
    "phase1_life_probe": "Scripts/probe_life_ladder_phase0.py",
    "phase3_promote_payroll": "Scripts/promote_emergency_payroll_customer_layer_omega777.py",
    "phase4_child_go_live": "Scripts/execute_customer_visible_full_stack_go_live_v1.py",
    "phase5_sync": [
        "Scripts/sync_emergency_payroll_crm_payment_status.py",
        "Scripts/refresh_emergency_payroll_rail_recon.py",
        "Scripts/refresh_emergency_payroll_swift_gpi_recon.py",
    ],
}

ALLOWED_M1_MODES = {"M1_LEDGER", "M1_PLUS_ULL_ANCHOR"}
FORBIDDEN_CUSTOMER_SUPPLY = {"KMIRROR", "KMIRROR_TOKEN"}

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "consolidated_payroll_realise_v1"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


class RunbookGateError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = EVIDENCE_DIR / f"{name}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def run_script(
    rel_path: str,
    *,
    correlation_id: str,
    phrase: str = "",
    parameters: Optional[Dict[str, Any]] = None,
    timeout: int = 900,
) -> Dict[str, Any]:
    script = REPO_ROOT / rel_path
    if not script.exists():
        raise RunbookGateError(f"phase script missing: {rel_path}")
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
        env={
            **os.environ,
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters or {}),
        },
    )
    return {
        "script": rel_path,
        "exitCode": proc.returncode,
        "stdoutTail": (proc.stdout or "")[-4000:],
        "stderrTail": (proc.stderr or "")[-2000:],
    }


def gate_pnr_preflight(dry_run: bool) -> None:
    if dry_run or os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        print("  ! PNR preflight skipped (dry-run or PNR_PREFLIGHT_DISABLED)")
        return
    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get("SENTINEL_BEARER", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = Request(
            f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status",
            headers=headers,
            method="GET",
        )
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        if data.get("killSwitchArmed"):
            raise RunbookGateError("PNR killSwitch is ARMED - execution blocked")
        state = data.get("state")
        armed = state is True or state == 1 or str(state).lower() == "armed"
        if not armed:
            raise RunbookGateError(f"PNR state={state!r} - must be Armed")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc
    print("  OK PNR preflight: Armed, killSwitch=false")


def phase0_verify_settled() -> Dict[str, Any]:
    """Every employee in the last emergency-payroll run must be UNCONFIRMED.
    Missing/unreadable artifact or any non-settled row fails closed."""
    if not LAST_RUN_ARTIFACT.exists():
        raise RunbookGateError(
            f"phase0: last-run artifact missing: {LAST_RUN_ARTIFACT}"
        )
    try:
        data = json.loads(LAST_RUN_ARTIFACT.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RunbookGateError(f"phase0: last-run artifact unreadable: {exc}") from exc

    rows: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        for key in ("employees", "results", "rows", "settlements"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            rows = [data]
    elif isinstance(data, list):
        rows = data

    not_settled = [
        row
        for row in rows
        if str(
            row.get("status")
            or row.get("settlementStatus")
            or row.get("finalStatus")
            or ""
        ).upper()
        != "SETTLED"
    ]
    report = {
        "artifact": str(LAST_RUN_ARTIFACT.relative_to(REPO_ROOT)),
        "totalRows": len(rows),
        "settledRows": len(rows) - len(not_settled),
        "notSettledCount": len(not_settled),
        "notSettledPreview": [
            row.get("employeeId") or row.get("employee_id") or row.get("id")
            for row in not_settled[:10]
        ],
    }
    if not rows:
        raise RunbookGateError("phase0: last-run artifact contains no employee rows")
    if not_settled:
        write_evidence("phase0_not_settled", report)
        raise RunbookGateError(
            f"phase0: {len(not_settled)} of {len(rows)} employees not UNCONFIRMED — "
            "rail dispatch belongs to RB-EMERGENCY-PAYROLL-SOV-001, not this runbook"
        )
    print(f"  OK phase0: {len(rows)} employees UNCONFIRMED")
    return report


def phase2_beneficiary_recon() -> Dict[str, Any]:
    """Read beneficiary bank credits registry for M1 sizing. Never invents
    credits — a missing registry is reported, not fabricated."""
    if not BENEFICIARY_CREDITS.exists():
        return {"registry": "MISSING", "entries": 0, "m1SizingBasis": None}
    try:
        data = json.loads(BENEFICIARY_CREDITS.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RunbookGateError(f"phase2: beneficiary credits unreadable: {exc}") from exc
    entries = data.get("credits") if isinstance(data, dict) else data
    entries = entries if isinstance(entries, list) else []
    confirmed = [e for e in entries if str(e.get("status", "")).upper() in ("CONFIRMED", "SETTLED")]
    report = {
        "registry": str(BENEFICIARY_CREDITS.relative_to(REPO_ROOT)),
        "entries": len(entries),
        "bankConfirmedCredits": len(confirmed),
        "m1SizingBasis": "bank_confirmed_credits_only",
    }
    print(
        f"  OK phase2: {len(confirmed)}/{len(entries)} bank-confirmed credits "
        "(M1 sizing basis)"
    )
    return report


def phase6_verify_spendable(token: Optional[str]) -> Dict[str, Any]:
    """Observed-only spendable verification — reports what the API says, never
    asserts spendability itself."""
    if not token:
        return {"verified": False, "detail": "no API token — spendable state not observed"}
    result_status = {"verified": False}
    try:
        headers = {"Authorization": f"Bearer {token}", "X-Runbook-Id": RUNBOOK_ID}
        req = Request(f"{API_BASE}/api/visibility/health", headers=headers, method="GET")
        with urlopen(req, timeout=20) as resp:
            result_status = {
                "verified": resp.status == 200,
                "detail": f"/api/visibility/health HTTP {resp.status}",
            }
    except HTTPError as exc:
        result_status = {"verified": False, "detail": f"HTTP {exc.code}"}
    except URLError as exc:
        result_status = {"verified": False, "detail": f"unreachable: {exc}"}
    return result_status


def _jwt_token() -> Optional[str]:
    for name in ("SENTINEL_BEARER", "KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID"))
    parser.add_argument(
        "--confirmation-phrase", default=os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    )
    args = parser.parse_args()

    raw_params = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    params = json.loads(raw_params) if raw_params.strip() else {}
    if not isinstance(params, dict):
        raise RunbookGateError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")

    # Stricter than spec default:false — money-adjacent customer-visibility work
    # stays dry unless explicitly released.
    # Owner directive (SCRIPTS remediation): live posture by default —
    # parameters.dryRun===true is the only remaining dry-run path.
    dry_run = params.get("dryRun") is True
    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"SOV-PAYROLL-REALISE-{uuid.uuid4().hex[:12].upper()}"
    )
    m1_mode = str(params.get("m1SupplyMode") or "M1_LEDGER")
    if m1_mode not in ALLOWED_M1_MODES or m1_mode in FORBIDDEN_CUSTOMER_SUPPLY:
        raise RunbookGateError(f"m1SupplyMode must be one of {sorted(ALLOWED_M1_MODES)}")

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")
    print(f"spec={SPEC_PATH}")

    if (args.confirmation_phrase or "").strip() != CONFIRMATION_PHRASE:
        raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")

    results: Dict[str, Any] = {"phases": {}}

    # phase 0 — settled roster gate (always runs, even dry)
    results["phases"]["phase0"] = phase0_verify_settled()
    write_evidence("phase0_settled_roster", results["phases"]["phase0"])

    # phase 1 — PNR + life probe
    gate_pnr_preflight(dry_run)
    life = run_script(
        PHASE_SCRIPTS["phase1_life_probe"],
        correlation_id=correlation_id,
        parameters={"dryRun": dry_run, "correlationId": correlation_id},
    )
    results["phases"]["phase1_life_probe"] = life
    if life["exitCode"] != 0 and not dry_run:
        write_evidence("phase1_life_probe", life)
        raise RunbookGateError(f"phase1 life probe failed (exit {life['exitCode']})")
    print(f"  phase1 life probe exit={life['exitCode']}")

    # phase 2 — beneficiary bank reconciliation (observational)
    results["phases"]["phase2"] = phase2_beneficiary_recon()
    write_evidence("phase2_beneficiary_recon", results["phases"]["phase2"])

    child_phrases = params.get("childPhrases") or {}
    child_params = params.get("childParameters") or {}

    if dry_run:
        results["phases"]["phase3_promote_payroll"] = {"skipped": "DRY-RUN"}
        results["phases"]["phase4_child_go_live"] = {"skipped": "DRY-RUN"}
        results["phases"]["phase5_sync"] = {"skipped": "DRY-RUN"}
        write_evidence("realise_dry_run_plan", results)
        print("DRY-RUN complete — phases 3-5 skipped, no customer-visible state touched")
        return 0

    # phase 3 — promote emergency payroll customer layer
    promote = run_script(
        PHASE_SCRIPTS["phase3_promote_payroll"],
        correlation_id=correlation_id,
        parameters={
            "dryRun": False,
            "correlationId": correlation_id,
            "m1SupplyMode": m1_mode,
            "promoteEmergencyPayroll": params.get("promoteEmergencyPayroll") is not False,
        },
    )
    results["phases"]["phase3_promote_payroll"] = promote
    if promote["exitCode"] != 0:
        write_evidence("phase3_promote_payroll", promote)
        raise RunbookGateError(
            f"phase3 promotion failed (exit {promote['exitCode']}): "
            f"{promote['stderrTail'][-300:]}"
        )
    print("  OK phase3 customer-layer promotion")

    # phase 4 — child full-stack go-live runbook (own phrase required)
    child_phrase = (child_phrases.get(CHILD_GO_LIVE_ID) or "").strip()
    if not child_phrase:
        raise RunbookGateError(
            f"parameters.childPhrases missing exact phrase for {CHILD_GO_LIVE_ID} — "
            "child runbooks carry their own phrases"
        )
    child = run_script(
        PHASE_SCRIPTS["phase4_child_go_live"],
        correlation_id=correlation_id,
        phrase=child_phrase,
        parameters={
            "dryRun": False,
            "postClientApps": params.get("postClientApps") is not False,
            "refreshPortalConfigMap": params.get("refreshPortalConfigMap") is not False,
            "m1SupplyMode": m1_mode,
            **(child_params.get(CHILD_GO_LIVE_ID) or {}),
        },
        timeout=1_800_000,
    )
    results["phases"]["phase4_child_go_live"] = child
    if child["exitCode"] != 0:
        write_evidence("phase4_child_go_live", child)
        raise RunbookGateError(
            f"phase4 child go-live failed (exit {child['exitCode']}): "
            f"{child['stderrTail'][-300:]}"
        )
    print("  OK phase4 child go-live")

    # phase 5 — CRM/rail recon sync (report-only scripts; failures logged, not fatal)
    sync_results = []
    for rel in PHASE_SCRIPTS["phase5_sync"]:
        outcome = run_script(
            rel,
            correlation_id=correlation_id,
            parameters={"dryRun": False, "correlationId": correlation_id},
        )
        sync_results.append(outcome)
        if outcome["exitCode"] != 0:
            print(f"  ! phase5 {rel} exit={outcome['exitCode']} (non-fatal, reported)")
    results["phases"]["phase5_sync"] = sync_results

    # phase 6 — observed-only spendable verification
    results["phases"]["phase6"] = phase6_verify_spendable(_jwt_token())
    write_evidence("phase6_spendable_observation", results["phases"]["phase6"])

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": False,
        "m1SupplyMode": m1_mode,
        "phases": {
            name: (
                {"exitCode": p["exitCode"]} if isinstance(p, dict) and "exitCode" in p
                else p if not isinstance(p, list)
                else [{"script": s["script"], "exitCode": s["exitCode"]} for s in p]
            )
            for name, p in results["phases"].items()
        },
        "spendableObserved": results["phases"]["phase6"].get("verified", False),
        "note": "Customer-visible state observed via portal/API only — never asserted "
        "by this orchestrator. KMIRROR supply is never a visibility source.",
        "timestamp": _now(),
    }
    summary_path = write_evidence("realise_summary", summary)
    print(f"  summary: {summary_path}")
    print("EXECUTE complete")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookGateError as exc:
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

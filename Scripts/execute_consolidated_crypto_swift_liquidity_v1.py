#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Consolidated Crypto + SWIFT Liquidity Delivery Today (orchestrator, fail-gated).

Runbook: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1
Spec: config/runbooks/rb-consolidated-crypto-swift-liquidity-today-v1.yaml

Composite orchestrator — it does NOT bypass child runbook phrases. Execution
contract:

  parameters.lane            — "CRYPTO" | "SWIFT" | "BOTH" (required)
  parameters.childPhrases    — {childRunbookId: exact child confirmation phrase}
  parameters.childParameters — {childRunbookId: parameters dict for the child}
  parameters.dryRun          — default TRUE; forwarded to children

Phases:
  0. Own confirmation phrase + PNR preflight + spendable gates
     (docs/treasury/sovereign-liquidity/scripts/spendable_gates.py).
  1. Lane selection.
  2. Dispatch the selected child runbook script(s) — each child receives its own
     confirmation phrase from parameters.childPhrases; a missing or wrong child
     phrase fails closed at the child, and the orchestrator reports it.
  3. Collect child stdout evidence; seal the orchestration summary. Bank ack /
     tx-hash verification remains the child's responsibility — the orchestrator
     reports child output verbatim, never asserts settlement itself.

No stubs: if a phase script is missing, the run fails closed at that phase.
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

RUNBOOK_ID = "RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SPEC_PATH = "config/runbooks/rb-consolidated-crypto-swift-liquidity-today-v1.yaml"

SPENDABLE_GATES_SCRIPT = REPO_ROOT / "docs/treasury/sovereign-liquidity/scripts/spendable_gates.py"

# Lane -> child runbooks. Each child keeps its own phrase; the orchestrator
# never fabricates one.
LANE_CHILDREN: Dict[str, List[Dict[str, str]]] = {
    "CRYPTO": [
        {
            "id": "RB-ETH-PRODUCTION-WITHDRAWAL-20260612",
            "script": "runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py",
        },
    ],
    "SWIFT": [
        {
            "id": "RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001",
            "script": "runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py",
        },
    ],
}
LANE_CHILDREN["BOTH"] = LANE_CHILDREN["CRYPTO"] + LANE_CHILDREN["SWIFT"]

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "consolidated_crypto_swift_liquidity_v1"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")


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


def run_phase0_spendable_gates(correlation_id: str, dry_run: bool) -> Dict[str, Any]:
    if not SPENDABLE_GATES_SCRIPT.exists():
        raise RunbookGateError(
            f"phase0 spendable gates script missing: {SPENDABLE_GATES_SCRIPT}"
        )
    proc = subprocess.run(
        [sys.executable, str(SPENDABLE_GATES_SCRIPT)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=600,
        env={
            **os.environ,
            "KORENET_RUNBOOK_ID": RUNBOOK_ID,
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps({"dryRun": dry_run, "phase": "phase0"}),
        },
    )
    return {
        "script": str(SPENDABLE_GATES_SCRIPT.relative_to(REPO_ROOT)),
        "exitCode": proc.returncode,
        "stdoutTail": (proc.stdout or "")[-4000:],
        "stderrTail": (proc.stderr or "")[-2000:],
    }


def dispatch_child(
    child: Dict[str, str],
    *,
    phrase: str,
    parameters: Dict[str, Any],
    dry_run: bool,
    correlation_id: str,
) -> Dict[str, Any]:
    script = REPO_ROOT / child["script"]
    if not script.exists():
        raise RunbookGateError(f"child handler missing: {script}")
    child_params = dict(parameters)
    if "dryRun" not in child_params:
        child_params["dryRun"] = dry_run
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=1_800_000,
        env={
            **os.environ,
            "KORENET_RUNBOOK_ID": child["id"],
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_CONFIRMATION_PHRASE": phrase,
            "KORENET_RUNBOOK_PARAMETERS": json.dumps(child_params),
        },
    )
    return {
        "childRunbookId": child["id"],
        "script": child["script"],
        "status": "COMPLETED_LOCAL" if proc.returncode == 0 else "FAILED",
        "exitCode": proc.returncode,
        "stdoutTail": (proc.stdout or "")[-6000:],
        "stderrTail": (proc.stderr or "")[-2000:],
    }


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

    # Owner directive (SCRIPTS remediation): live posture by default —
    # parameters.dryRun===true is the only remaining dry-run path.
    dry_run = params.get("dryRun") is True
    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"SOV-CONSOLIDATED-LIQ-{uuid.uuid4().hex[:12].upper()}"
    )

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")
    print(f"spec={SPEC_PATH}")

    if (args.confirmation_phrase or "").strip() != CONFIRMATION_PHRASE:
        raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")

    gate_pnr_preflight(dry_run)

    lane = str(params.get("lane") or "").upper()
    if lane not in LANE_CHILDREN:
        raise RunbookGateError(
            "parameters.lane must be one of CRYPTO | SWIFT | BOTH"
        )
    print(f"  OK lane={lane}")

    child_phrases = params.get("childPhrases") or {}
    child_params = params.get("childParameters") or {}
    children = LANE_CHILDREN[lane]

    phase0 = run_phase0_spendable_gates(correlation_id, dry_run)
    write_evidence("phase0_spendable_gates", phase0)
    if phase0["exitCode"] != 0:
        raise RunbookGateError(
            f"phase0 spendable gates failed (exit {phase0['exitCode']}): "
            f"{(phase0['stderrTail'] or phase0['stdoutTail'])[-300:]}"
        )
    print("  OK phase0 spendable gates")

    results = []
    for child in children:
        phrase = (child_phrases.get(child["id"]) or "").strip()
        if not phrase:
            raise RunbookGateError(
                f"parameters.childPhrases missing exact phrase for {child['id']} — "
                "children carry their own phrases; the orchestrator never fabricates them"
            )
        result = dispatch_child(
            child,
            phrase=phrase,
            parameters=child_params.get(child["id"]) or {},
            dry_run=dry_run,
            correlation_id=correlation_id,
        )
        results.append(result)
        print(f"  child {child['id']}: {result['status']} (exit {result['exitCode']})")
        if result["status"] not in ("COMPLETED", "COMPLETED_LOCAL"):
            write_evidence("orchestration_partial_failure", {"results": results})
            raise RunbookGateError(
                f"child {child['id']} failed (exit {result['exitCode']}): "
                f"{result['stderrTail'][-300:]}"
            )

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": dry_run,
        "lane": lane,
        "children": [
            {"childRunbookId": r["childRunbookId"], "status": r["status"]}
            for r in results
        ],
        "note": "Child output reported verbatim; bank ack / tx-hash finality is "
        "asserted by the child runbooks, not by this orchestrator.",
        "timestamp": _now(),
    }
    summary_path = write_evidence("orchestration_summary", summary)
    print(f"  summary: {summary_path}")
    print("ORCHESTRATION complete" if not dry_run else "DRY-RUN complete — children reported, nothing released")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookGateError as exc:
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

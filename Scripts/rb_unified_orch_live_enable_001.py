#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RB-UNIFIED-ORCH-LIVE-ENABLE-001 — gated arming transition for
SovereignStackUnifiedOrchestrator (ships UN-ARMED; this handler implements the
gated executor side of the arming transition).

Machine-checkable gates (FAIL_CLOSED on any miss):
  shadow-evidence   : SHADOW_RUN_EVIDENCE file exists + sha256 matches spec
  readiness-green   : docs/runbooks/tools/golive_readiness_check.py exits 0
  pnr-armed         : PNR preflight state=Armed AND killSwitchArmed=false

Non-machine gates (must be supplied by the human operator):
  quorum-approved   : --quorum-evidence-ref pointing at a collated quorum file
                      with >=3 distinct Ed25519 APPROVE signatures
  executemode-flip  : --execute flag (the operator's in-context flip)
  confirmation-phrase: exact phrase via --confirmation-phrase

Default mode is DRY-RUN: every gate is evaluated and reported, nothing is armed.
With --execute + all gates green, the handler emits the arm-instruction record
(evidence + EventBus envelope) consumed by the governed liveConfig application.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

RUNBOOK_ID = "RB-UNIFIED-ORCH-LIVE-ENABLE-001"
REQUIRED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO = Path(os.environ.get("REPO_ROOT", "."))
SHADOW_EVIDENCE = (
    REPO
    / "docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-UNIFIED-ORCH-SHADOW-001_20260726T045729Z.json"
)
SHADOW_HASH = "9c38bf55bfb159ac5ad88d4ec6873fa0f43d5214d918f9a053a69467d6afd74a"
READINESS_CHECK = REPO / "docs/runbooks/tools/golive_readiness_check.py"
EVIDENCE_DIR = Path(
    os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence")
)


def gate_shadow_evidence() -> dict:
    if not SHADOW_EVIDENCE.exists():
        return {
            "gate": "shadow-evidence",
            "ok": False,
            "reason": "evidence_file_missing",
        }
    digest = hashlib.sha256(SHADOW_EVIDENCE.read_bytes()).hexdigest()
    return {
        "gate": "shadow-evidence",
        "ok": digest == SHADOW_HASH,
        "reason": (
            "hash_match" if digest == SHADOW_HASH else f"hash_mismatch:{digest[:16]}"
        ),
    }


def gate_readiness() -> dict:
    if not READINESS_CHECK.exists():
        return {"gate": "readiness-green", "ok": False, "reason": "tool_missing"}
    proc = subprocess.run(
        [sys.executable, str(READINESS_CHECK)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    return {
        "gate": "readiness-green",
        "ok": proc.returncode == 0,
        "reason": (proc.stdout or proc.stderr or "")[-300:],
    }


def gate_pnr() -> dict:
    url = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")
    token = (
        os.environ.get("PNR_PREFLIGHT_TOKEN") or os.environ.get("SENTINEL_BEARER") or ""
    )
    timeout_ms = int(os.environ.get("PNR_PREFLIGHT_TIMEOUT_MS", "20000"))
    try:
        status_path = os.environ.get(
            "PNR_PREFLIGHT_STATUS_PATH", "/api/v1/pnr/go-live/status"
        )
        req = urllib.request.Request(f"{url}{status_path}")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=timeout_ms / 1000) as r:
            data = json.loads(r.read().decode())
        ok = (
            data.get("state") in ("Armed", "armed", 1, "1")
            and data.get("killSwitchArmed") is False
        )
        return {"gate": "pnr-armed", "ok": ok, "reason": json.dumps(data)[:300]}
    except Exception as exc:  # fail closed
        return {"gate": "pnr-armed", "ok": False, "reason": f"preflight_error:{exc}"}


def gate_quorum(ref: str) -> dict:
    if not ref:
        return {"gate": "quorum-approved", "ok": False, "reason": "no_evidence_ref"}
    p = Path(ref)
    if not p.is_absolute():
        p = REPO / ref
    if not p.exists():
        return {"gate": "quorum-approved", "ok": False, "reason": "evidence_not_found"}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        signers = {
            s.get("signer")
            for s in data.get("signatures", [])
            if s.get("verdict") == "APPROVE" and s.get("algorithm") == "Ed25519"
        }
        ok = len(signers) >= 3
        return {
            "gate": "quorum-approved",
            "ok": ok,
            "reason": f"approvers={len(signers)}",
            "signers": sorted(signers),
        }
    except Exception as exc:
        return {
            "gate": "quorum-approved",
            "ok": False,
            "reason": f"evidence_parse:{exc}",
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=RUNBOOK_ID)
    ap.add_argument("--correlation-id", default="")
    ap.add_argument("--confirmation-phrase", default="")
    ap.add_argument("--quorum-evidence-ref", default="")
    ap.add_argument(
        "--execute",
        action="store_true",
        help="Human executeMode flip — required for arming",
    )
    ap.add_argument("--output-json", default="")
    args = ap.parse_args()

    cid = args.correlation_id or os.environ.get("KORENET_CORRELATION_ID", "")
    gates = [
        gate_shadow_evidence(),
        gate_readiness(),
        gate_pnr(),
        gate_quorum(args.quorum_evidence_ref),
        {
            "gate": "executemode-flip",
            "ok": args.execute,
            "reason": "flag_present" if args.execute else "dry_run_no_execute_flag",
        },
        {
            "gate": "confirmation-phrase",
            "ok": args.confirmation_phrase == REQUIRED_PHRASE,
            "reason": (
                "exact_match"
                if args.confirmation_phrase == REQUIRED_PHRASE
                else "missing_or_incorrect"
            ),
        },
    ]
    all_green = all(g["ok"] for g in gates)
    report = {
        "runbookId": RUNBOOK_ID,
        "correlationId": cid,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "mode": "LIVE_ARM" if args.execute else "DRY_RUN",
        "gates": gates,
        "allGatesGreen": all_green,
        "armed": False,
    }
    if all_green and args.execute:
        report["armed"] = True
        report["armInstruction"] = {
            "component": "SovereignStackUnifiedOrchestrator",
            "module": "korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator",
            "executeMode": True,
            "liveConfigKeys": [
                "KORENET_SQL_CONNECTION_STRING",
                "GLOBAL_SYNC_RAILS_ENDPOINT",
                "GLOBAL_SYNC_UV_ENDPOINT",
                "GLOBAL_SYNC_LEDGER_ENDPOINT",
                "GLOBAL_SYNC_UETR_FILE",
                "SERVICE_BUS_NAMESPACE_FQDN",
                "LICK_HMAC_KEY",
            ],
            "appliedBy": "HUMAN_OPERATOR_VIA_GATED_EXECUTOR",
            "eventTopics": ["korenet-infrastructure-events", "quest-decision-log"],
        }
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out = EVIDENCE_DIR / f"ARM_{RUNBOOK_ID}_{cid or 'nocid'}.json"
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["evidencePath"] = str(out)
    print(json.dumps(report))
    if args.output_json:
        Path(args.output_json).write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
    return 0 if all_green else 2


if __name__ == "__main__":
    sys.exit(main())

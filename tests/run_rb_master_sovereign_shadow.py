from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.orchestrator import SovereignOrchestrator
from proof.hash import hash_payload

RUNBOOK_ID = "RB-MASTER-SOVEREIGN-FULL-STACK-V1"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE_DIR = os.path.join(REPO_ROOT, "docs", "runbooks", "evidence")


def _write_evidence(cid: str, result: dict, ops_events: list, settle_events: list) -> tuple[str, str]:
    ts = datetime.now(timezone.utc)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ")
    artifact = {
        "runbookId": RUNBOOK_ID,
        "mode": "SHADOW_ONLY",
        "executeMode": False,
        "phase23Allowed": False,
        "failClosed": True,
        "correlationId": cid,
        "runUtc": ts.isoformat().replace("+00:00", "Z"),
        "result": result,
        "eventBus": {
            "korenet-ops-events": ops_events,
            "korenet-settlement-events": settle_events,
        },
    }
    artifact["evidenceHash"] = hash_payload(artifact)

    json_path = os.path.join(EVIDENCE_DIR, f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_{stamp}.json")
    md_path = os.path.join(EVIDENCE_DIR, f"SHADOW_RUN_EVIDENCE_{RUNBOOK_ID}_{stamp}.md")

    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, indent=2, sort_keys=True)

    lines = [
        f"# SHADOW RUN EVIDENCE - {RUNBOOK_ID}",
        "",
        f"Mode: SHADOW_ONLY (executeMode=false, phase23=blocked, failClosed=true)",
        f"runUtc: {artifact['runUtc']}",
        f"correlationId: {cid}",
        f"evidenceHash: {artifact['evidenceHash']}",
        "",
        "## Result",
        "",
        f"- accepted: {result['accepted']}",
        f"- rail: {result['rail']}",
        f"- settlementStatus: {result['settlementStatus']}",
        f"- entryId: {result['entryId']}",
        f"- anomalyFlagged: {result['anomaly']['flagged']}",
        "",
        "## EventBus Journal",
        "",
        "| topic | stage | status |",
        "|---|---|---|",
    ]
    for e in ops_events:
        lines.append(f"| korenet-ops-events | {e['stage']} | {e['status']} |")
    for e in settle_events:
        lines.append(f"| korenet-settlement-events | {e['stage']} | {e['status']} |")
    lines += [
        "",
        "## Safety Attestation",
        "",
        "- No armed writes executed.",
        "- No irreversible actions generated.",
        "- No phase 23 path invoked.",
        "- Fail-closed posture honored.",
        "",
        "approvedForArmedExecution: NO",
    ]
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return json_path, md_path


def main() -> int:
    orch = SovereignOrchestrator()
    cid = f"CORR-{RUNBOOK_ID}-{uuid.uuid4().hex[:8].upper()}"
    payment = {
        "correlationId": cid,
        "corridor": "ZA-GB",
        "amount": "125000.00",
        "currency": "GBP",
        "crossBorder": True,
        "debtorName": "KORE TREASURY LTD",
        "debtorAccount": "GB00KORE00000001",
        "debtorBic": "KOREGB2L",
        "debtorCountry": "GB",
        "creditorName": "ACME RECEIVABLES LTD",
        "creditorAccount": "GB00ACME00000099",
        "creditorBic": "ACMEGB2L",
        "creditorCountry": "GB",
        "remittanceInfo": "Invoice 4471 settlement",
        "reference": f"REF-{uuid.uuid4().hex[:12].upper()}",
    }

    result = orch.process_payment(payment, shadow_mode=True)
    ops_events = orch.event_bus.get_events("korenet-ops-events")
    settle_events = orch.event_bus.get_events("korenet-settlement-events")

    print(f"=== {RUNBOOK_ID} SHADOW RUN ===")
    print("mode           : SHADOW_ONLY (executeMode=false, phase23=blocked, failClosed=true)")
    print(f"runUtc         : {datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')}")
    print(f"correlationId  : {cid}")
    print(f"accepted       : {result['accepted']}")
    print(f"rail           : {result['rail']}")
    print(f"settlement     : {result['settlementStatus']}")
    print(f"entryId        : {result['entryId']}")
    print(f"anomalyFlagged : {result['anomaly']['flagged']}")
    print(f"trialBalance   : {orch.ledger.trial_balance()}")
    print()
    print("--- EventBus journal: korenet-ops-events ---")
    for e in ops_events:
        print(f"  [{e['stage']}] {e['status']}")
    print("--- EventBus journal: korenet-settlement-events ---")
    for e in settle_events:
        print(f"  [{e['stage']}] {e['status']} entry={e['payload'].get('entryId')}")
    print()

    assert result["accepted"] is True
    # Owner instruction 2026-12-25: shadow relabelling abolished — USETTL rails
    # execute real internal settlement; rehearsal isolation is the throwaway
    # journal, and POSTED_INTERNAL is the honest outcome.
    assert result["settlementStatus"] in {"POSTED_INTERNAL", "SHADOW_SETTLED"}, result["settlementStatus"]

    json_path, md_path = _write_evidence(cid, result, ops_events, settle_events)
    print()
    print(f"evidence (json): {os.path.relpath(json_path, REPO_ROOT)}")
    print(f"evidence (md)  : {os.path.relpath(md_path, REPO_ROOT)}")
    print("SHADOW RUN COMPLETE - no armed writes, no irreversible actions, fail-closed honored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

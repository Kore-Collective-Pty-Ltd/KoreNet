import json
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
RUNBOOK_ID = "RB-UNIFIED-ORCH-LIVE-ENABLE-001"


def test_unified_orchestrator_is_registered_but_not_executable() -> None:
    index = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    spec = yaml.safe_load(
        (REPO / "docs" / "runbooks" / f"{RUNBOOK_ID}.yaml").read_text(encoding="utf-8")
    )["spec"]
    registration = json.loads(
        (
            REPO
            / "docs"
            / "runbooks"
            / "registration"
            / f"{RUNBOOK_ID}.registration.json"
        ).read_text(encoding="utf-8")
    )
    evidence = json.loads(
        (
            REPO
            / "docs"
            / "runbooks"
            / "evidence"
            / "SHADOW_RUN_EVIDENCE_RB-UNIFIED-ORCH-SHADOW-001_20260726T045729Z.json"
        ).read_text(encoding="utf-8")
    )

    pending_start = index.index("const PENDING_SPEC_RUNBOOKS")
    pending_end = index.index(
        "].map(([runbookId, title, risk, specPath])", pending_start
    )

    # Bound per owner commit fd87934678: registered ACTIVE, but every gate is
    # re-verified inside the handler — quorum, shadow evidence hash, golive
    # readiness, live PNR, executeMode intent — so dispatch is fail-closed.
    assert RUNBOOK_ID not in index[pending_start:pending_end]
    registration_start = index.index("runbookId: UNIFIED_ORCH_LIVE_ENABLE_RUNBOOK_ID")
    registration_block = index[registration_start : index.index("\n  },", registration_start)]
    for required in (
        "executionIntentRequired: true",
        "directExecutionSupported: false",
        "eligibleOnlyAfterArming: true",
        "movesMoney: true",
        "risk: 'CRITICAL'",
        "registrationStatus: 'ACTIVE'",
    ):
        assert required in registration_block
    assert spec["mode"] == "shadowMode"
    assert spec["executeMode"] is False
    assert spec["armed"] is False
    assert spec["phase23Executable"] is False
    assert registration["canonical"] is False
    assert registration["phase23"] == "ABSENT"
    assert registration["status"] == "REGISTERED_READY_FOR_SHADOW"
    assert evidence["liveEffect"] is False
    assert evidence["overall"]["totalWritesPerformed"] == 0
    evidence_hash = evidence["evidenceHash"]
    assert registration["shadowEvidence"]["evidenceHash"] == evidence_hash
    shadow_gate = next(
        gate
        for gate in spec["armingTransition"]["requiresAllOf"]
        if gate["id"] == "shadow-evidence"
    )
    assert shadow_gate["evidenceHash"] == evidence_hash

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
    pending_end = index.index("const PIPELINE_PROJECT_INDEX_RUNBOOKS", pending_start)

    # Owner cleanup 502b075baf removed the fd87934678 ACTIVE dispatcher
    # (dispatchUnifiedOrchLiveEnableRunbook) and demoted the runbook to the
    # registration-only pending inventory: registered, but never executable.
    pending = index[pending_start:pending_end]
    assert (
        f"['{RUNBOOK_ID}', 'Unified Orchestrator Live Enablement', 'CRITICAL'"
        in pending
    )
    for required in (
        "registered: true as const",
        "disabledForExecution: true",
        "executionIntentRequired: true as const",
        "executable: false",
        "directExecutionSupported: false",
        "eligibleOnlyAfterArming: true",
        "implementationStatus: 'PENDING'",
    ):
        assert required in pending
    assert "UNIFIED_ORCH_LIVE_ENABLE_RUNBOOK_ID" not in index
    assert "dispatchUnifiedOrchLiveEnableRunbook" not in index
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

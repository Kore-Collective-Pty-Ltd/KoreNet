"""Tests for Scripts/omega_convergence.py (OmegaPrime W015)."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import omega_convergence as oc  # noqa: E402


def _state():
    return {
        "schema": "korenet/omega-program-state/v1",
        "correlationId": "corr-test",
        "system": {"openGapTotal": 51},
        "tracks": {
            "OMEGAFULL": {"verdict": "NOT-ATTAINED", "definition": "d"},
            "OMEGAPRIME": {"verdict": "NOT-ATTAINED", "definition": "d"},
            "OMEGAFINAL": {"verdict": "NOT-ATTAINED", "definition": "d"},
        },
        "wavePlan": {"nextWave": 0, "eligibleGapIds": ["G1"], "blockedGaps": [{"id": "G2"}]},
    }


def _missions(completed=16):
    return [
        {
            "missionId": f"OMP-W{i:03d}",
            "missionName": f"Mission {i}",
            "executionStatus": "COMPLETED" if i <= completed else "PROPOSED",
        }
        for i in range(1, 17)
    ]


def test_all_completed_and_attained_converges():
    state = _state()
    for t in state["tracks"].values():
        t["verdict"] = "ATTAINED"
    conv = oc.build_convergence(state, _missions(16), "http://x")
    assert conv["convergence"]["verdict"] == "CONVERGED"
    assert conv["missionProgram"]["allCompleted"] is True


def test_incomplete_missions_not_converged():
    conv = oc.build_convergence(_state(), _missions(14), "http://x")
    assert conv["convergence"]["verdict"] == "NOT-CONVERGED"
    assert conv["missionProgram"]["completedMissions"] == 14
    assert any("mission registry" in b for b in conv["convergence"]["blockers"])


def test_unreachable_registry_not_converged():
    conv = oc.build_convergence(_state(), None, "http://x")
    assert conv["convergence"]["verdict"] == "NOT-CONVERGED"
    assert conv["missionProgram"]["registryReachable"] is False
    assert conv["missionProgram"]["allCompleted"] is False


def test_missing_missions_flagged():
    conv = oc.build_convergence(_state(), _missions()[:10], "http://x")
    rows = conv["missionProgram"]["missions"]
    assert rows[10]["present"] is False
    assert rows[10]["status"] is None


def test_load_program_state_fail_closed(tmp_path):
    with pytest.raises(SystemExit):
        oc.load_program_state(tmp_path / "nope.json")


def test_load_program_state_schema_guard(tmp_path):
    bad = tmp_path / "state.json"
    bad.write_text(json.dumps({"schema": "wrong"}))
    with pytest.raises(SystemExit):
        oc.load_program_state(bad)


def test_emit_audit_written(tmp_path):
    conv = oc.build_convergence(_state(), _missions(16), "http://x")
    out = tmp_path / "audit.md"
    oc.emit_audit(conv, _state(), out)
    text = out.read_text()
    assert "NOT-CONVERGED" in text
    assert "OMP-W016" in text
    assert "blockers" in text.lower() or "Blockers" in text

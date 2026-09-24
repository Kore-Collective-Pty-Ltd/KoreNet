"""Source contract: a GodMode-bypassed phase must not count as a completed phase.

``ExecuteComprehensiveGlobalOrchestrationAsync`` runs four fail-gated phases and
returns ``AllPhasesComplete`` as ``completedPhases == 4``. Each GodMode escape
hatch previously incremented ``completedPhases``, so a run in which every phase
failed still reported four of four complete. Bypasses are counted separately and
never contribute to the completion total.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SERVICE = (
    Path(__file__).resolve().parents[1]
    / "Common.Fabric"
    / "Services"
    / "LedgerMergeSyncUnifyIntegrateOrchestrator.cs"
)

METHOD = "ExecuteComprehensiveGlobalOrchestrationAsync"

BYPASS_MARKERS = (
    'phases.Add("UV_PIPELINE:BYPASSED_GODMODE");',
    'phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");',
    'phases.Add("TX_STORE:ERROR");',
    'phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");',
)


def _source() -> str:
    assert SERVICE.is_file(), f"missing {SERVICE}"
    return SERVICE.read_text(encoding="utf-8-sig")


def _method_body(source: str) -> str:
    start = source.index(f" {METHOD}(")
    remainder = source[start:]
    end = re.search(r"\n    public ", remainder)
    return remainder[: end.start()] if end else remainder


def test_bypass_counter_exists() -> None:
    assert "int bypassedPhases = 0;" in _method_body(_source())


@pytest.mark.parametrize("marker", BYPASS_MARKERS)
def test_bypass_path_does_not_increment_completed(marker: str) -> None:
    body = _method_body(_source())
    assert marker in body, f"bypass path missing: {marker}"
    # Inspect the remainder of the catch block that records the bypass.
    tail = body[body.index(marker) + len(marker) :]
    block = tail[: tail.index("}")]
    assert (
        "completedPhases++" not in block
    ), f"bypass {marker} still counts as a completed phase"
    assert "bypassedPhases++" in block, f"bypass {marker} is not counted as a bypass"


def test_completion_total_excludes_bypasses() -> None:
    body = _method_body(_source())
    # One increment per phase, on the success path only.
    assert body.count("completedPhases++") == len(BYPASS_MARKERS)
    assert body.count("bypassedPhases++") == len(BYPASS_MARKERS)


def test_bypass_count_is_reported() -> None:
    body = _method_body(_source())
    assert "completedPhases, bypassedPhases, totalPhases = 4" in body
    assert body.count("completedPhases, bypassedPhases, totalPhases = 4") == 2


def test_fail_gate_still_throws_without_godmode() -> None:
    body = _method_body(_source())
    assert body.count("if (!godMode) throw;") == 2
    assert body.count("catch (Exception ex) when (godMode)") == 2

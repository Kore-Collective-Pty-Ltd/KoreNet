"""Tests for the GlobalPipelines core-cycle rehearsal switch.

The switch decides whether the service drives the 13 core cycles. Those cycles
are individually fail-closed on SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT, so enabling
this alone measures without writing.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.orchestration import globalpipelines_service as svc


@pytest.mark.parametrize("value", ["TRUE", "True", "1", "yes", " true", ""])
def test_only_literal_true_enables_core_cycles(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A truthy-looking value must not start the core loop."""
    monkeypatch.setenv("GLOBALPIPELINES_CORE_CYCLES", value)
    assert svc._core_cycles_enabled() is False


def test_core_cycles_default_to_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GLOBALPIPELINES_CORE_CYCLES", raising=False)
    assert svc._core_cycles_enabled() is False


def test_core_cycles_enabled_by_literal_true(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GLOBALPIPELINES_CORE_CYCLES", "true")
    assert svc._core_cycles_enabled() is True


def test_enabling_the_rehearsal_does_not_enable_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The two switches are independent: rehearsing must not imply writing."""
    monkeypatch.setenv("GLOBALPIPELINES_CORE_CYCLES", "true")
    monkeypatch.delenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", raising=False)

    from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
        SovereignStackUnifiedOrchestrator,
    )

    assert svc._core_cycles_enabled() is True
    assert SovereignStackUnifiedOrchestrator().live_effect is False

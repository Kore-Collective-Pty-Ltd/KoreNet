"""Unit tests for the ML feedback producer SDK (emit + context manager)."""

from __future__ import annotations

import pytest

from korenet_infrastructure.ml_feedback import agent_trace, emit_agent_trace
from korenet_infrastructure.ml_feedback.models import AgentTraceEvent


class _Capture:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def __call__(self, topic, payload) -> None:
        self.events.append({"topic": topic, **dict(payload)})


def test_emit_builds_valid_trace_and_publishes():
    cap = _Capture()
    corr = emit_agent_trace(
        agent_id="benjii",
        prompt="q",
        response="r",
        model="gpt-5.4-pro",
        deployment="gpt-5.4-pro",
        latency_ms=42.0,
        prompt_tokens=5,
        completion_tokens=7,
        publish=cap,
    )
    assert len(cap.events) == 1
    ev = cap.events[0]
    assert ev["topic"] == "korenet-ai-feedback"
    assert ev["agent_id"] == "benjii"
    assert ev["correlation_id"] == corr
    assert ev["source"] == "korenet-agent"
    # Payload must round-trip back into the consumer's AgentTraceEvent contract.
    parsed = AgentTraceEvent.from_dict(ev)
    assert parsed.agent_id == "benjii"
    assert parsed.completion_tokens == 7


def test_emit_is_fail_gated_never_raises():
    def boom(topic, payload):
        raise RuntimeError("bus down")

    # Must not raise — observability emit cannot break the agent path.
    corr = emit_agent_trace(agent_id="a", prompt="q", response="r", publish=boom)
    assert isinstance(corr, str) and corr


def test_context_manager_captures_latency_and_success():
    cap = _Capture()
    with agent_trace(agent_id="livinci-codex", prompt="q", model="gpt-4.1", publish=cap) as t:
        t.set_response("answer", completion_tokens=11)
        t.set_rating(5)
    assert len(cap.events) == 1
    ev = cap.events[0]
    assert ev["success"] is True
    assert ev["response"] == "answer"
    assert ev["completion_tokens"] == 11
    assert ev["user_rating"] == 5
    assert ev["latency_ms"] is not None and ev["latency_ms"] >= 0.0


def test_context_manager_captures_failure_and_reraises():
    cap = _Capture()
    with pytest.raises(ValueError):
        with agent_trace(agent_id="a", prompt="q", publish=cap):
            raise ValueError("model exploded")
    assert len(cap.events) == 1
    ev = cap.events[0]
    assert ev["success"] is False
    assert ev["error_code"] == "ValueError"


def test_ground_truth_attached_to_metadata():
    cap = _Capture()
    with agent_trace(agent_id="a", prompt="q", publish=cap) as t:
        t.set_response("r")
        t.set_ground_truth("expected")
    assert cap.events[0]["metadata"]["ground_truth"] == "expected"

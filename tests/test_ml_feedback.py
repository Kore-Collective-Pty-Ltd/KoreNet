"""Unit tests for the KoreNet ML feedback loop.

Covers pure logic (models, curation, promotion gate, evaluation parsing) and a
full end-to-end cycle using injected fakes — no Azure services required.
"""

from __future__ import annotations

import json
import os
import tempfile

import pytest

from korenet_infrastructure.ml_feedback import (
    AgentTraceEvent,
    EvaluationMetric,
    EvaluationResult,
    FeedbackLoopSettings,
    PromotionGate,
    PromotionThresholds,
    curate_records,
    curate_trace,
    write_jsonl,
)
from korenet_infrastructure.ml_feedback.evaluation import FoundryEvaluator
from korenet_infrastructure.ml_feedback.loop import FeedbackLoop


# --------------------------------------------------------------------------- #
# models
# --------------------------------------------------------------------------- #
def test_trace_from_dict_requires_ids():
    with pytest.raises(ValueError):
        AgentTraceEvent.from_dict({"prompt": "hi"})
    with pytest.raises(ValueError):
        AgentTraceEvent.from_dict({"agent_id": "a"})


def test_trace_from_dict_camel_and_snake_and_extra():
    event = AgentTraceEvent.from_dict(
        {
            "agentId": "benjii",
            "correlationId": "c-1",
            "promptTokens": 10,
            "completionTokens": 5,
            "userRating": 5,
            "custom_field": "kept",
        }
    )
    assert event.agent_id == "benjii"
    assert event.correlation_id == "c-1"
    assert event.prompt_tokens == 10
    assert event.completion_tokens == 5
    assert event.user_rating == 5
    assert event.metadata["custom_field"] == "kept"


# --------------------------------------------------------------------------- #
# curation
# --------------------------------------------------------------------------- #
def test_quality_score_prefers_explicit_rating():
    rec = curate_trace(
        AgentTraceEvent(agent_id="a", correlation_id="c", prompt="q", response="r", user_rating=5)
    )
    assert rec.quality_score == 1.0
    rec_low = curate_trace(
        AgentTraceEvent(agent_id="a", correlation_id="c", prompt="q", response="r", user_rating=1)
    )
    assert rec_low.quality_score == 0.0


def test_quality_score_failure_is_zero():
    rec = curate_trace(
        AgentTraceEvent(agent_id="a", correlation_id="c", prompt="q", response="r", success=False)
    )
    assert rec.quality_score == 0.0


def test_curate_records_dedupes_and_drops_empty():
    events = [
        AgentTraceEvent(agent_id="a", correlation_id="dup", prompt="q1", response="r1"),
        AgentTraceEvent(agent_id="a", correlation_id="dup", prompt="q1", response="r2"),
        AgentTraceEvent(agent_id="a", correlation_id="empty", prompt="q2", response=""),
        AgentTraceEvent(agent_id="a", correlation_id="noq", prompt="", response="r"),
    ]
    records = curate_records(events)
    assert len(records) == 1
    assert records[0].correlation_id == "dup"
    assert records[0].response == "r2"  # last write wins


def test_total_tokens_summed():
    rec = curate_trace(
        AgentTraceEvent(
            agent_id="a", correlation_id="c", prompt="q", response="r",
            prompt_tokens=7, completion_tokens=3,
        )
    )
    assert rec.total_tokens == 10


def test_write_jsonl_roundtrip():
    records = curate_records(
        [AgentTraceEvent(agent_id="a", correlation_id="c", prompt="q", response="r")]
    )
    with tempfile.TemporaryDirectory() as d:
        path = write_jsonl(records, os.path.join(d, "out.jsonl"))
        lines = open(path, encoding="utf-8").read().splitlines()
        assert len(lines) == 1
        row = json.loads(lines[0])
        assert row["query"] == "q"
        assert row["metadata"]["agent_id"] == "a"


# --------------------------------------------------------------------------- #
# promotion gate
# --------------------------------------------------------------------------- #
def _result(metrics, count=100):
    return EvaluationResult(
        evaluation_id="e1",
        dataset_id="ds",
        model="gpt-5.4-pro",
        deployment="gpt-5.4-pro",
        record_count=count,
        metrics=metrics,
        correlation_id="c1",
    )


def test_gate_promotes_when_all_thresholds_met():
    metrics = [
        EvaluationMetric("groundedness", 4.5),
        EvaluationMetric("relevance", 4.2),
        EvaluationMetric("coherence", 4.1),
        EvaluationMetric("hallucination_rate", 0.01, higher_is_better=False),
    ]
    decision = PromotionGate().evaluate(_result(metrics))
    assert decision.promote is True
    assert "all thresholds satisfied" in decision.reasons


def test_gate_fails_closed_on_missing_metric():
    metrics = [EvaluationMetric("groundedness", 4.5)]
    decision = PromotionGate().evaluate(_result(metrics))
    assert decision.promote is False
    assert any("missing required metric: relevance" in r for r in decision.reasons)


def test_gate_fails_on_low_metric_and_high_hallucination():
    metrics = [
        EvaluationMetric("groundedness", 3.0),
        EvaluationMetric("relevance", 4.2),
        EvaluationMetric("coherence", 4.1),
        EvaluationMetric("hallucination_rate", 0.20, higher_is_better=False),
    ]
    decision = PromotionGate().evaluate(_result(metrics))
    assert decision.promote is False
    assert any("groundedness" in r and "below minimum" in r for r in decision.reasons)
    assert any("hallucination_rate" in r and "above maximum" in r for r in decision.reasons)


def test_gate_fails_on_insufficient_sample():
    metrics = [
        EvaluationMetric("groundedness", 4.5),
        EvaluationMetric("relevance", 4.2),
        EvaluationMetric("coherence", 4.1),
    ]
    decision = PromotionGate().evaluate(_result(metrics, count=5))
    assert decision.promote is False
    assert any("insufficient sample size" in r for r in decision.reasons)


def test_thresholds_from_mapping_override():
    t = PromotionThresholds.from_mapping(
        {"minimums": {"groundedness": 3.0}, "required_metrics": ["groundedness"], "min_record_count": 1}
    )
    decision = PromotionGate(t).evaluate(_result([EvaluationMetric("groundedness", 3.5)], count=1))
    assert decision.promote is True


# --------------------------------------------------------------------------- #
# evaluation parsing
# --------------------------------------------------------------------------- #
def test_parse_result_shapes_metrics():
    settings = _test_settings()
    ev = FoundryEvaluator(settings, token_provider=lambda: "tok")
    body = {"id": "eval-123", "metrics": {"groundedness": 4.4, "hallucination_rate": 0.02, "junk": "x"}}
    result = ev.parse_result(body, dataset_path="ds", record_count=50, correlation_id="c")
    assert result.evaluation_id == "eval-123"
    assert result.metric("groundedness").value == 4.4
    assert result.metric("hallucination_rate").higher_is_better is False
    assert result.metric("junk") is None  # non-numeric dropped


# --------------------------------------------------------------------------- #
# end-to-end cycle with fakes
# --------------------------------------------------------------------------- #
def _test_settings() -> FeedbackLoopSettings:
    with tempfile.TemporaryDirectory() as d:
        staging = d
    return FeedbackLoopSettings(
        servicebus_namespace="ns",
        feedback_topic="korenet-ai-feedback",
        feedback_subscription="ml-feedback-loop",
        verdict_topic="korenet-ai-feedback-verdicts",
        max_messages=10,
        receive_timeout_s=1,
        foundry_account_resource_id="rid",
        foundry_project_endpoint="https://example/api/projects/p",
        evaluation_deployment="gpt-5.4-pro",
        evaluation_model="gpt-5.4-pro",
        onelake_account_url="https://onelake.dfs.fabric.microsoft.com",
        onelake_filesystem="ws",
        onelake_dataset_path="Files/ml_feedback",
        staging_dir=tempfile.mkdtemp(),
    )


class _FakeIngestor:
    def __init__(self, events):
        self._events = events

    def drain(self):
        return self._events

    def ingest_all(self):
        return self._events


class _FakeStager:
    def upload(self, local_path, *, remote_name=None):
        assert os.path.exists(local_path)
        return "ws/Files/ml_feedback/" + os.path.basename(local_path)


class _FakeEvaluator:
    def submit(self, dataset_path, records, *, correlation_id=None):
        return EvaluationResult(
            evaluation_id="eval-xyz",
            dataset_id=dataset_path,
            model="gpt-5.4-pro",
            deployment="gpt-5.4-pro",
            record_count=len(records),
            metrics=[
                EvaluationMetric("groundedness", 4.6),
                EvaluationMetric("relevance", 4.3),
                EvaluationMetric("coherence", 4.2),
                EvaluationMetric("hallucination_rate", 0.01, higher_is_better=False),
            ],
            correlation_id=correlation_id or "c",
        )


def test_full_cycle_promotes_and_publishes():
    settings = _test_settings()
    events = [
        AgentTraceEvent(
            agent_id="benjii", correlation_id=f"c{i}", prompt=f"q{i}", response=f"r{i}",
            prompt_tokens=5, completion_tokens=5,
        )
        for i in range(40)
    ]
    published = []
    loop = FeedbackLoop(
        settings,
        ingestor=_FakeIngestor(events),
        stager=_FakeStager(),
        evaluator=_FakeEvaluator(),
        gate=PromotionGate(),
        verdict_publisher=published.append,
    )
    report = loop.run_cycle()
    assert report.ingested == 40
    assert report.curated == 40
    assert report.decision is not None
    assert report.decision.promote is True
    assert len(published) == 1
    assert published[0]["eventType"] == "ml.feedback.promotion.decided"
    assert published[0]["promote"] is True


def test_full_cycle_skips_when_no_records():
    settings = _test_settings()
    published = []
    loop = FeedbackLoop(
        settings,
        ingestor=_FakeIngestor([]),
        stager=_FakeStager(),
        evaluator=_FakeEvaluator(),
        gate=PromotionGate(),
        verdict_publisher=published.append,
    )
    report = loop.run_cycle()
    assert report.curated == 0
    assert report.skipped_reason == "no-curated-records"
    assert report.decision is None
    assert published == []


# --------------------------------------------------------------------------- #
# Full-system ML ingestion: multi-source config + tolerant system mapping.
# --------------------------------------------------------------------------- #


def test_default_sources_cover_all_system_data(monkeypatch):
    from korenet_infrastructure.ml_feedback.config import (
        DEFAULT_SYSTEM_SOURCE_TOPICS,
    )

    for var in ("FEEDBACK_SOURCES", "FEEDBACK_INGEST_ALL_SYSTEM_DATA"):
        monkeypatch.delenv(var, raising=False)
    settings = FeedbackLoopSettings.from_env()
    topics = {s.topic for s in settings.feedback_sources}
    # Strict agent-feedback topic plus every system-data topic.
    assert "korenet-ai-feedback" in topics
    for t in DEFAULT_SYSTEM_SOURCE_TOPICS:
        assert t in topics
    primary = next(s for s in settings.feedback_sources if s.topic == "korenet-ai-feedback")
    assert primary.mode == "strict"
    system = next(s for s in settings.feedback_sources if s.topic == "korenet-settlement-errors")
    assert system.mode == "system"
    assert system.subscription == "ml-ingest"


def test_system_data_can_be_disabled(monkeypatch):
    monkeypatch.delenv("FEEDBACK_SOURCES", raising=False)
    monkeypatch.setenv("FEEDBACK_INGEST_ALL_SYSTEM_DATA", "false")
    settings = FeedbackLoopSettings.from_env()
    assert [s.topic for s in settings.feedback_sources] == ["korenet-ai-feedback"]


def test_explicit_feedback_sources_override(monkeypatch):
    monkeypatch.setenv("FEEDBACK_SOURCES", "topic-a:sub-a:strict,topic-b")
    settings = FeedbackLoopSettings.from_env()
    assert [(s.topic, s.subscription, s.mode) for s in settings.feedback_sources] == [
        ("topic-a", "sub-a", "strict"),
        ("topic-b", "ml-ingest", "system"),
    ]


def test_system_event_without_agent_id_is_not_dropped():
    """A genuine system error event (no agent_id) must map, not raise."""
    event = AgentTraceEvent.from_system_event(
        {
            "correlationId": "corr-1",
            "severity": "HIGH",
            "source": "mcp-settlement",
            "error": {"code": "E1", "message": "settlement failed"},
            "context": {"corridor": "ZA-EU"},
        },
        "korenet-settlement-errors",
    )
    assert event.agent_id == "mcp-settlement"
    assert event.correlation_id == "corr-1"
    assert event.success is False
    assert event.response == "settlement failed"
    assert event.error_code == "E1"
    assert event.metadata["sourceTopic"] == "korenet-settlement-errors"
    # And it curates into a usable training row.
    rows = curate_records([event])
    assert len(rows) == 1


def test_system_event_synthesises_identity_from_topic():
    event = AgentTraceEvent.from_system_event({"foo": "bar"}, "sentinel-events")
    assert event.agent_id == "system:sentinel-events"
    assert event.correlation_id.startswith("sys-sentinel-events-")
    assert event.metadata["sourceTopic"] == "sentinel-events"


def test_system_event_rejects_non_object():
    with pytest.raises(ValueError):
        AgentTraceEvent.from_system_event(["not", "an", "object"], "korenet-vault-errors")


def test_ingest_all_drains_every_source(monkeypatch):
    """ingest_all iterates all configured sources, isolating per-source failure."""
    from korenet_infrastructure.ml_feedback.config import FeedbackSource
    from korenet_infrastructure.ml_feedback.ingestion import FeedbackIngestor

    settings = _test_settings()
    object.__setattr__(
        settings,
        "feedback_sources",
        (
            FeedbackSource("korenet-ai-feedback", "ml-feedback-loop", "strict"),
            FeedbackSource("korenet-settlement-errors", "ml-ingest", "system"),
            FeedbackSource("broken-topic", "ml-ingest", "system"),
        ),
    )
    ingestor = FeedbackIngestor(settings)

    drained: list[str] = []

    def fake_drain_source(source):
        drained.append(source.topic)
        if source.topic == "broken-topic":
            raise RuntimeError("subscription not found")
        return [
            AgentTraceEvent(agent_id=source.topic, correlation_id=f"c-{source.topic}")
        ]

    monkeypatch.setattr(ingestor, "_drain_source", fake_drain_source)
    events = ingestor.ingest_all()
    # All three sources attempted; the broken one isolated, the other two yield events.
    assert drained == ["korenet-ai-feedback", "korenet-settlement-errors", "broken-topic"]
    assert len(events) == 2

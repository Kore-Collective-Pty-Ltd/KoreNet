"""Tests for the AI/ML inference cycle and the corpus vector field.

The sovereign stack ``aiml`` cycle calls ``run_inference_cycle`` and reports
``stats['scored']``, so both the method name and that key are part of the
contract between the two modules.
"""

from __future__ import annotations

import asyncio

import pytest

from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    SovereignStackUnifiedOrchestrator,
)
from korenet_infrastructure.services.ai_ml_pipeline_orchestrator import (
    AiMlPipelineOrchestrator,
)

CORRIDOR_ENTRIES = [
    {"text": "settlement corridor ZA UK rtgs", "kind": "semantic"},
    {"text": "settlement corridor ZA UK samos", "kind": "semantic"},
    {"text": "settlement corridor ZA UK payshap", "kind": "semantic"},
]
OUTLIER_ENTRY = {"text": "completely unrelated giraffe topic", "kind": "semantic"}


def _seeded(entries: list[dict]) -> AiMlPipelineOrchestrator:
    pipeline = AiMlPipelineOrchestrator()
    pipeline.mesh.ingest(
        instance_id="i1", kore_id="KID-1", aligned=True, entries=entries
    )
    return pipeline


# --------------------------------------------------------------------------- #
#  Contract with the sovereign stack aiml cycle
# --------------------------------------------------------------------------- #
def test_orchestrator_exposes_the_method_the_aiml_cycle_calls() -> None:
    """_cycle_aiml calls run_inference_cycle; a rename here breaks that cycle."""
    assert hasattr(AiMlPipelineOrchestrator, "run_inference_cycle")


def test_aiml_cycle_call_signature_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cycle must be able to invoke it with no arguments."""
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "true")
    stats = asyncio.run(_seeded(CORRIDOR_ENTRIES).run_inference_cycle())

    assert "scored" in stats
    assert isinstance(stats["scored"], int)
    assert SovereignStackUnifiedOrchestrator  # cycle's owning class is importable


# --------------------------------------------------------------------------- #
#  Corpus vector field
# --------------------------------------------------------------------------- #
def test_corpus_entries_are_scoreable() -> None:
    """Regression: the corpus stores 'embedding', not 'vector'.

    Reading the wrong key made every entry silently unscoreable.
    """
    stats = asyncio.run(_seeded(CORRIDOR_ENTRIES).run_inference_cycle())

    assert stats["scored"] == 3
    assert stats["unscoreable"] == 0


def test_training_batch_vectors_are_populated() -> None:
    """Regression: build_training_batch emitted None for every vector."""
    batch = _seeded(CORRIDOR_ENTRIES).build_training_batch()

    assert batch
    assert all(item["vector"] for item in batch)


# --------------------------------------------------------------------------- #
#  Scoring behaviour
# --------------------------------------------------------------------------- #
def test_outlier_scores_below_on_topic_entries() -> None:
    pipeline = _seeded(CORRIDOR_ENTRIES + [OUTLIER_ENTRY])

    stats = asyncio.run(pipeline.run_inference_cycle(min_confidence=0.5))

    assert stats["scored"] == 4
    assert stats["lowConfidence"] == 1
    assert stats["lowConfidenceIds"]


def test_scoring_is_deterministic() -> None:
    """The same corpus must always yield the same scores."""
    pipeline = _seeded(CORRIDOR_ENTRIES)

    first = asyncio.run(pipeline.run_inference_cycle())
    second = asyncio.run(pipeline.run_inference_cycle())

    assert first["meanScore"] == second["meanScore"]


def test_empty_corpus_reports_nothing_rather_than_zero_score() -> None:
    """An unmeasured mean must be null, not a fabricated 0.0."""
    stats = asyncio.run(AiMlPipelineOrchestrator().run_inference_cycle())

    assert stats["scored"] == 0
    assert stats["meanScore"] is None


def test_unscoreable_entries_are_reported_not_scored_as_zero() -> None:
    """A missing embedding must be counted separately, never treated as 0.0."""

    class _MeshWithBadEntry:
        def snapshot(self) -> dict:
            return {"corpus": [{"memoryId": "m1", "kind": "semantic"}]}

    pipeline = AiMlPipelineOrchestrator(mesh=_MeshWithBadEntry())

    stats = asyncio.run(pipeline.run_inference_cycle())

    assert stats["scored"] == 0
    assert stats["unscoreable"] == 1
    assert stats["meanScore"] is None


def test_inference_failure_is_raised_not_swallowed() -> None:
    """NO_SILENT_FAILURES: a broken corpus must not look like a scoring run."""

    class _BrokenMesh:
        def snapshot(self) -> dict:
            raise RuntimeError("corpus unavailable")

    events: list = []
    pipeline = AiMlPipelineOrchestrator(mesh=_BrokenMesh(), event_sink=events.append)

    with pytest.raises(RuntimeError):
        asyncio.run(pipeline.run_inference_cycle())

    assert any(e["eventType"].endswith("failed.v1") for e in events)
    assert events[-1]["auditTopic"] == "korenet-infrastructure-errors"

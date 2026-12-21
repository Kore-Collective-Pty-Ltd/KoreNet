"""KoreNet ML/AI feedback loop with ingestion.

A production feedback loop that:
  1. Ingests agent interaction trace events from the Service Bus topic
     ``korenet-ai-feedback`` (peek-lock, with explicit complete/deadletter).
  2. Curates raw traces into normalised :class:`FeedbackRecord` rows and
     materialises them as a JSONL (and optional Parquet) dataset.
  3. Uploads the curated dataset to OneLake / Fabric for the Foundry project.
  4. Submits a Foundry batch evaluation over the curated dataset.
  5. Applies a deterministic promotion gate over the evaluation metrics and
     publishes the verdict back to the Service Bus.

Pure-logic components (:mod:`curation`, :mod:`promotion`) have no external
dependencies and are fully unit-tested. I/O components lazily import the Azure
SDKs so the package imports cleanly in environments without them installed.
"""

from __future__ import annotations

from .config import FeedbackLoopSettings
from .curation import curate_records, curate_trace, write_jsonl, write_parquet
from .models import (
    AgentTraceEvent,
    EvaluationMetric,
    EvaluationResult,
    FeedbackRecord,
    PromotionDecision,
)
from .promotion import PromotionGate, PromotionThresholds
from .producer import TraceContext, agent_trace, emit_agent_trace

__all__ = [
    "FeedbackLoopSettings",
    "AgentTraceEvent",
    "FeedbackRecord",
    "EvaluationMetric",
    "EvaluationResult",
    "PromotionDecision",
    "PromotionGate",
    "PromotionThresholds",
    "curate_trace",
    "curate_records",
    "write_jsonl",
    "write_parquet",
    "emit_agent_trace",
    "agent_trace",
    "TraceContext",
]

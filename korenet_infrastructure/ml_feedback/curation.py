"""Curation: raw agent traces -> normalised, evaluation-ready feedback rows.

Pure functions with no external dependencies (Parquet is optional). Fully
deterministic so they can be unit-tested without any Azure services.
"""

from __future__ import annotations

import json
import os
from typing import Iterable, Sequence

from .models import AgentTraceEvent, FeedbackRecord


def derive_quality_score(event: AgentTraceEvent) -> float:
    """Derive a 0.0..1.0 quality score for a trace.

    Preference order:
      1. Explicit user rating (1..5) -> linear map to 0..1.
      2. Heuristic from success + presence of a non-trivial response.

    The heuristic is intentionally simple and transparent; the authoritative
    quality signal comes later from the Foundry evaluators. This score is a
    pre-filter / sampling weight, not a ground-truth label.
    """
    if event.user_rating is not None:
        rating = max(1, min(5, int(event.user_rating)))
        return round((rating - 1) / 4.0, 4)

    if not event.success:
        return 0.0

    response_len = len((event.response or "").strip())
    if response_len == 0:
        return 0.1
    # Saturating curve: short answers score lower, longer substantive answers
    # approach (but never reach) 1.0 without an explicit rating.
    score = 0.5 + min(0.45, response_len / 4000.0)
    return round(score, 4)


def curate_trace(event: AgentTraceEvent) -> FeedbackRecord:
    """Normalise a single trace event into a :class:`FeedbackRecord`."""
    total_tokens = (event.prompt_tokens or 0) + (event.completion_tokens or 0)
    ground_truth = str(event.metadata.get("ground_truth", "")) if event.metadata else ""
    return FeedbackRecord(
        agent_id=event.agent_id,
        correlation_id=event.correlation_id,
        model=event.model,
        deployment=event.deployment,
        query=event.prompt,
        response=event.response,
        ground_truth=ground_truth,
        success=event.success,
        latency_ms=float(event.latency_ms) if event.latency_ms is not None else 0.0,
        total_tokens=total_tokens,
        quality_score=derive_quality_score(event),
        tenant_id=event.tenant_id,
        timestamp=event.timestamp,
    )


def curate_records(
    events: Iterable[AgentTraceEvent],
    *,
    min_query_chars: int = 1,
    drop_empty_responses: bool = True,
    deduplicate: bool = True,
) -> list[FeedbackRecord]:
    """Curate a batch of trace events with quality gating + de-duplication.

    - Drops traces whose query is shorter than ``min_query_chars``.
    - Optionally drops traces with an empty response.
    - Optionally de-duplicates on ``correlation_id`` (last write wins).
    """
    by_corr: dict[str, FeedbackRecord] = {}
    ordered: list[FeedbackRecord] = []
    for event in events:
        if len((event.prompt or "").strip()) < min_query_chars:
            continue
        if drop_empty_responses and len((event.response or "").strip()) == 0:
            continue
        record = curate_trace(event)
        if deduplicate:
            by_corr[record.correlation_id] = record
        else:
            ordered.append(record)
    return list(by_corr.values()) if deduplicate else ordered


def write_jsonl(records: Sequence[FeedbackRecord], path: str) -> str:
    """Write evaluation rows as JSONL. Returns the absolute path written."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record.to_eval_row(), separators=(",", ":")))
            fh.write("\n")
    return os.path.abspath(path)


def write_parquet(records: Sequence[FeedbackRecord], path: str) -> str:
    """Write the curated dataset to Parquet.

    Requires ``pyarrow``; raises a clear error (never silently degrades) if it
    is not installed, so callers can fall back to :func:`write_jsonl` explicitly.
    """
    try:
        import pyarrow as pa  # type: ignore
        import pyarrow.parquet as pq  # type: ignore
    except ImportError as exc:  # pragma: no cover - exercised only without pyarrow
        raise RuntimeError(
            "pyarrow is required for Parquet output; install pyarrow or use write_jsonl"
        ) from exc

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    columns = {
        "agent_id": [r.agent_id for r in records],
        "correlation_id": [r.correlation_id for r in records],
        "model": [r.model for r in records],
        "deployment": [r.deployment for r in records],
        "query": [r.query for r in records],
        "response": [r.response for r in records],
        "ground_truth": [r.ground_truth for r in records],
        "success": [r.success for r in records],
        "latency_ms": [r.latency_ms for r in records],
        "total_tokens": [r.total_tokens for r in records],
        "quality_score": [r.quality_score for r in records],
        "tenant_id": [r.tenant_id for r in records],
        "timestamp": [r.timestamp for r in records],
    }
    table = pa.table(columns)
    pq.write_table(table, path)
    return os.path.abspath(path)

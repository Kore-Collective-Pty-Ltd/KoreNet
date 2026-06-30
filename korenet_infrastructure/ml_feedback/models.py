"""Domain models for the KoreNet ML feedback loop.

Dependency-free dataclasses so the models import and serialise anywhere
(no pydantic / azure requirement for the core data contracts).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True, slots=True)
class AgentTraceEvent:
    """A single raw agent-interaction trace emitted onto the feedback topic.

    This is the wire contract consumed from Service Bus. Only ``agent_id`` and
    ``correlation_id`` are strictly required; everything else is optional so the
    loop is resilient to partial producers.
    """

    agent_id: str
    correlation_id: str
    prompt: str = ""
    response: str = ""
    model: str = ""
    deployment: str = ""
    latency_ms: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    success: bool = True
    error_code: str | None = None
    user_rating: int | None = None  # explicit 1..5 thumbs feedback, if any
    tenant_id: str | None = None
    timestamp: str = field(default_factory=_utcnow_iso)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "AgentTraceEvent":
        """Build a trace event from a decoded Service Bus payload.

        Unknown keys are folded into ``metadata`` rather than dropped, and
        missing required keys raise ``ValueError`` so the message is dead-lettered
        with a clear reason instead of silently lost.
        """
        if not isinstance(raw, Mapping):
            raise ValueError("trace payload must be a JSON object")

        known = {f for f in cls.__dataclass_fields__ if f != "metadata"}
        agent_id = raw.get("agent_id") or raw.get("agentId")
        correlation_id = raw.get("correlation_id") or raw.get("correlationId")
        if not agent_id:
            raise ValueError("trace payload missing 'agent_id'")
        if not correlation_id:
            raise ValueError("trace payload missing 'correlation_id'")

        extra = {k: v for k, v in raw.items() if k not in known and k not in {"agentId", "correlationId"}}
        base_meta = dict(raw.get("metadata") or {})
        base_meta.update(extra)

        return cls(
            agent_id=str(agent_id),
            correlation_id=str(correlation_id),
            prompt=str(raw.get("prompt", "") or ""),
            response=str(raw.get("response", "") or ""),
            model=str(raw.get("model", "") or ""),
            deployment=str(raw.get("deployment", "") or ""),
            latency_ms=_opt_float(raw.get("latency_ms") if "latency_ms" in raw else raw.get("latencyMs")),
            prompt_tokens=_opt_int(raw.get("prompt_tokens") if "prompt_tokens" in raw else raw.get("promptTokens")),
            completion_tokens=_opt_int(
                raw.get("completion_tokens") if "completion_tokens" in raw else raw.get("completionTokens")
            ),
            success=bool(raw.get("success", True)),
            error_code=_opt_str(raw.get("error_code") if "error_code" in raw else raw.get("errorCode")),
            user_rating=_opt_int(raw.get("user_rating") if "user_rating" in raw else raw.get("userRating")),
            tenant_id=_opt_str(raw.get("tenant_id") if "tenant_id" in raw else raw.get("tenantId")),
            timestamp=str(raw.get("timestamp") or _utcnow_iso()),
            metadata=base_meta,
        )

    @classmethod
    def from_system_event(cls, raw: Mapping[str, Any], source_topic: str) -> "AgentTraceEvent":
        """Build a trace from heterogeneous KoreNet system telemetry.

        Used for full-system ML ingestion (error topics, graph / github /
        sentinel events). Unlike :meth:`from_dict`, this NEVER raises for a
        missing ``agent_id`` — the originating component, source, or topic is
        synthesised as the agent identity so genuine operational events are
        kept for training instead of being dead-lettered for shape. Only a
        non-object payload raises (and is dead-lettered as a real corruption).

        The event is framed as a learnable trace: the situation/context becomes
        the ``prompt`` and the outcome/error becomes the ``response``, with
        ``success`` inferred from severity. Everything is preserved in metadata.
        """
        if not isinstance(raw, Mapping):
            raise ValueError("system event payload must be a JSON object")

        correlation_id = (
            raw.get("correlation_id")
            or raw.get("correlationId")
            or f"sys-{source_topic}-{_utcnow_iso()}"
        )
        agent_id = (
            raw.get("agent_id")
            or raw.get("agentId")
            or raw.get("agent")
            or raw.get("source")
            or raw.get("component")
            or f"system:{source_topic}"
        )

        error = raw.get("error")
        error_message = ""
        error_code = raw.get("error_code") or raw.get("errorCode")
        if isinstance(error, Mapping):
            error_message = str(error.get("message", "") or "")
            error_code = error_code or error.get("code")
        elif error is not None:
            error_message = str(error)

        severity = str(raw.get("severity", "") or "").upper()
        event_type = str(raw.get("eventType") or raw.get("event") or source_topic)

        # Situation/context -> prompt; outcome/error -> response.
        context = raw.get("context")
        prompt = str(raw.get("prompt") or "")
        if not prompt:
            situation = {"eventType": event_type, "source": agent_id}
            if context is not None:
                situation["context"] = context
            prompt = json.dumps(situation, separators=(",", ":"), sort_keys=True, default=str)
        response = str(raw.get("response") or error_message or raw.get("message") or "")

        success_raw = raw.get("success")
        if success_raw is None:
            success = severity not in {"HIGH", "CRITICAL"} and error is None
        else:
            success = bool(success_raw)

        known = {f for f in cls.__dataclass_fields__ if f != "metadata"}
        camel = {"agentId", "correlationId", "errorCode", "userRating", "tenantId", "latencyMs"}
        metadata = dict(raw.get("metadata") or {})
        metadata.update({k: v for k, v in raw.items() if k not in known and k not in camel and k != "metadata"})
        metadata.setdefault("sourceTopic", source_topic)
        metadata.setdefault("eventType", event_type)
        if severity:
            metadata.setdefault("severity", severity)

        return cls(
            agent_id=str(agent_id),
            correlation_id=str(correlation_id),
            prompt=prompt,
            response=response,
            model=str(raw.get("model", "") or ""),
            deployment=str(raw.get("deployment", "") or ""),
            latency_ms=_opt_float(raw.get("latency_ms") if "latency_ms" in raw else raw.get("latencyMs")),
            prompt_tokens=_opt_int(raw.get("prompt_tokens") if "prompt_tokens" in raw else raw.get("promptTokens")),
            completion_tokens=_opt_int(
                raw.get("completion_tokens") if "completion_tokens" in raw else raw.get("completionTokens")
            ),
            success=success,
            error_code=_opt_str(error_code),
            user_rating=_opt_int(raw.get("user_rating") if "user_rating" in raw else raw.get("userRating")),
            tenant_id=_opt_str(raw.get("tenant_id") if "tenant_id" in raw else raw.get("tenantId")),
            timestamp=str(raw.get("timestamp") or _utcnow_iso()),
            metadata=metadata,
        )


@dataclass(frozen=True, slots=True)
class FeedbackRecord:
    """A normalised, evaluation-ready row derived from one or more traces."""

    agent_id: str
    correlation_id: str
    model: str
    deployment: str
    query: str
    response: str
    ground_truth: str
    success: bool
    latency_ms: float
    total_tokens: int
    quality_score: float  # 0.0..1.0 heuristic when no explicit rating present
    tenant_id: str | None
    timestamp: str

    def to_eval_row(self) -> dict[str, Any]:
        """Shape expected by Foundry dataset-based evaluation."""
        return {
            "query": self.query,
            "response": self.response,
            "ground_truth": self.ground_truth,
            "context": "",
            "metadata": {
                "agent_id": self.agent_id,
                "correlation_id": self.correlation_id,
                "model": self.model,
                "deployment": self.deployment,
                "success": self.success,
                "latency_ms": self.latency_ms,
                "total_tokens": self.total_tokens,
                "quality_score": self.quality_score,
                "tenant_id": self.tenant_id,
                "timestamp": self.timestamp,
            },
        }

    def to_json(self) -> str:
        return json.dumps(asdict(self), separators=(",", ":"), sort_keys=True)


@dataclass(frozen=True, slots=True)
class EvaluationMetric:
    name: str
    value: float
    higher_is_better: bool = True


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    evaluation_id: str
    dataset_id: str
    model: str
    deployment: str
    record_count: int
    metrics: Sequence[EvaluationMetric]
    correlation_id: str
    timestamp: str = field(default_factory=_utcnow_iso)

    def metric(self, name: str) -> EvaluationMetric | None:
        for m in self.metrics:
            if m.name == name:
                return m
        return None


@dataclass(frozen=True, slots=True)
class PromotionDecision:
    promote: bool
    deployment: str
    model: str
    reasons: Sequence[str]
    evaluation_id: str
    correlation_id: str
    timestamp: str = field(default_factory=_utcnow_iso)

    def to_event(self) -> dict[str, Any]:
        """Service Bus envelope for the promotion verdict."""
        return {
            "eventType": "ml.feedback.promotion.decided",
            "promote": self.promote,
            "deployment": self.deployment,
            "model": self.model,
            "reasons": list(self.reasons),
            "evaluationId": self.evaluation_id,
            "correlationId": self.correlation_id,
            "severity": "LOW" if self.promote else "MEDIUM",
            "source": "korenet-ml-feedback-loop",
            "timestamp": self.timestamp,
        }


def _opt_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _opt_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None

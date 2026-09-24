"""ML feedback producer SDK.

The complement to the feedback-loop consumer: any agent / model-serving path
calls this to emit an :class:`AgentTraceEvent` onto the ``korenet-ai-feedback``
Service Bus topic, which the hourly :mod:`korenet_infrastructure.ml_feedback`
loop drains, curates, evaluates, and gates on.

Two entry points:

* :func:`emit_agent_trace` — emit a fully-formed trace.
* :func:`agent_trace` — a context manager that auto-captures latency and
  success/failure around a model call and emits on exit.

Publishing is **fail-gated**: a bus failure is logged and surfaced, never
silently swallowed, and never propagated into the caller's request path (an
observability emit must not break a live agent turn).
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import contextmanager
from typing import Any, Callable, Iterator, Mapping

from .models import AgentTraceEvent

logger = logging.getLogger("korenet.ml_feedback.producer")

FEEDBACK_TOPIC = "korenet-ai-feedback"

# (topic, payload) -> None
PublishFn = Callable[[str, Mapping[str, Any]], None]


def _default_publish(topic: str, payload: Mapping[str, Any]) -> None:
    """Publish via the shared KoreNet event bus (routes to Service Bus)."""
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as eb

    eb(topic, dict(payload))


def emit_agent_trace(
    *,
    agent_id: str,
    correlation_id: str | None = None,
    prompt: str = "",
    response: str = "",
    model: str = "",
    deployment: str = "",
    latency_ms: float | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    success: bool = True,
    error_code: str | None = None,
    user_rating: int | None = None,
    tenant_id: str | None = None,
    metadata: Mapping[str, Any] | None = None,
    publish: PublishFn | None = None,
) -> str:
    """Emit one agent-interaction trace to the feedback topic.

    Returns the ``correlation_id`` used (generated if not supplied). Never
    raises into the caller — publish failures are fail-gated and logged.
    """
    correlation_id = correlation_id or str(uuid.uuid4())
    event = AgentTraceEvent(
        agent_id=agent_id,
        correlation_id=correlation_id,
        prompt=prompt,
        response=response,
        model=model,
        deployment=deployment,
        latency_ms=latency_ms,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        success=success,
        error_code=error_code,
        user_rating=user_rating,
        tenant_id=tenant_id,
        metadata=dict(metadata or {}),
    )
    payload = {
        "agent_id": event.agent_id,
        "correlation_id": event.correlation_id,
        "prompt": event.prompt,
        "response": event.response,
        "model": event.model,
        "deployment": event.deployment,
        "latency_ms": event.latency_ms,
        "prompt_tokens": event.prompt_tokens,
        "completion_tokens": event.completion_tokens,
        "success": event.success,
        "error_code": event.error_code,
        "user_rating": event.user_rating,
        "tenant_id": event.tenant_id,
        "timestamp": event.timestamp,
        "metadata": dict(event.metadata),
        "source": "korenet-agent",
    }
    _publisher = publish or _default_publish
    try:
        _publisher(FEEDBACK_TOPIC, payload)
    except Exception as exc:  # noqa: BLE001 - bus transport failure, fail-gated
        logger.error(
            "FAIL-GATE [feedback-producer] trace dropped agent=%s corr=%s: %s",
            agent_id, correlation_id, exc,
        )
    return correlation_id


@contextmanager
def agent_trace(
    *,
    agent_id: str,
    prompt: str = "",
    model: str = "",
    deployment: str = "",
    correlation_id: str | None = None,
    tenant_id: str | None = None,
    metadata: Mapping[str, Any] | None = None,
    publish: PublishFn | None = None,
) -> Iterator["TraceContext"]:
    """Wrap a model call: auto-captures latency + success/failure, emits on exit.

    Usage::

        with agent_trace(agent_id="benjii", prompt=q, model="gpt-5.4-pro") as t:
            resp = call_model(q)
            t.set_response(resp.text, completion_tokens=resp.usage.completion)

    On an exception inside the block the trace is emitted with ``success=False``
    and the exception type as ``error_code``, then the exception is re-raised.
    """
    ctx = TraceContext(
        agent_id=agent_id,
        prompt=prompt,
        model=model,
        deployment=deployment,
        correlation_id=correlation_id or str(uuid.uuid4()),
        tenant_id=tenant_id,
        metadata=dict(metadata or {}),
    )
    start = time.perf_counter()
    try:
        yield ctx
    except Exception as exc:  # noqa: BLE001 - capture, emit, then re-raise
        ctx._success = False
        ctx._error_code = type(exc).__name__
        raise
    finally:
        ctx._latency_ms = (time.perf_counter() - start) * 1000.0
        emit_agent_trace(
            agent_id=ctx.agent_id,
            correlation_id=ctx.correlation_id,
            prompt=ctx.prompt,
            response=ctx._response,
            model=ctx.model,
            deployment=ctx.deployment,
            latency_ms=ctx._latency_ms,
            prompt_tokens=ctx._prompt_tokens,
            completion_tokens=ctx._completion_tokens,
            success=ctx._success,
            error_code=ctx._error_code,
            user_rating=ctx._user_rating,
            tenant_id=ctx.tenant_id,
            metadata=ctx.metadata,
            publish=publish,
        )


class TraceContext:
    """Mutable trace state captured inside an :func:`agent_trace` block."""

    __slots__ = (
        "agent_id", "prompt", "model", "deployment", "correlation_id",
        "tenant_id", "metadata", "_response", "_prompt_tokens",
        "_completion_tokens", "_success", "_error_code", "_user_rating",
        "_latency_ms",
    )

    def __init__(
        self, *, agent_id, prompt, model, deployment, correlation_id, tenant_id, metadata
    ) -> None:
        self.agent_id = agent_id
        self.prompt = prompt
        self.model = model
        self.deployment = deployment
        self.correlation_id = correlation_id
        self.tenant_id = tenant_id
        self.metadata = metadata
        self._response = ""
        self._prompt_tokens: int | None = None
        self._completion_tokens: int | None = None
        self._success = True
        self._error_code: str | None = None
        self._user_rating: int | None = None
        self._latency_ms: float | None = None

    def set_response(
        self,
        response: str,
        *,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
    ) -> None:
        self._response = response or ""
        if prompt_tokens is not None:
            self._prompt_tokens = prompt_tokens
        if completion_tokens is not None:
            self._completion_tokens = completion_tokens

    def set_rating(self, rating: int) -> None:
        self._user_rating = rating

    def set_ground_truth(self, ground_truth: str) -> None:
        """Attach an expected answer for evaluator grounding (optional)."""
        self.metadata["ground_truth"] = ground_truth

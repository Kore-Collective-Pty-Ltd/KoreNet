"""Event Compliance Monitor — HTTP surface (FastAPI). Read-only / shadow-mode.

Reconciles observed workflow events against expectation rules and fans out
PASS / control-gap events. No financial or state execution.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .autohold import HoldRecommender, build_hold_envelope
from .config import load_settings
from .consumer import StreamConsumer
from .dashboard import build_summary, render_html
from .engine import ComplianceEngine
from .events import ComplianceEventPublisher
from .models import ControlCheck, ObservedEvent, Verdict
from .predictive import GapForecast, GapForecaster, RiskLevel, build_forecast_envelope
from .rules import default_rules
from .silence import SilenceDetector, build_silence_envelope
from . import truth_decisions

VERSION = "1.0.0"
SERVICE = "event-compliance-monitor"

_LOG = logging.getLogger("eventcompliance.app")

_settings = load_settings()
_engine = ComplianceEngine(default_rules())
_publisher = ComplianceEventPublisher(
    _settings.compliance_topic, _settings.service_bus_fqdn
)

# Phase 4 components (all pure-core; wired to the shared publisher for fan-out).
_silence = SilenceDetector(default_seconds=_settings.silence_default_seconds)
_forecaster = GapForecaster(
    warn_bps=_settings.forecast_warn_bps,
    critical_bps=_settings.forecast_critical_bps,
)
_recommender = HoldRecommender()

# In-memory ledgers (Phase 1 pattern). Production persists to the compliance store.
_checks: List[ControlCheck] = []
_forecasts: List[GapForecast] = []
_holds: List[Dict[str, object]] = []
_silence_alerts: List[Dict[str, object]] = []

# Live consumer wiring (populated at startup when the bus + input topics are set).
_consumer: Optional[StreamConsumer] = None
_consumer_task: Optional["asyncio.Task[None]"] = None
_silence_task: Optional["asyncio.Task[None]"] = None


def _record_check(check: ControlCheck) -> None:
    """Callback so consumer-driven checks appear in /status and /gaps too, and
    drive the Phase 4 signals (stream-liveness + money-workflow hold)."""
    _checks.append(check)
    # Durable internal-outcome decision for verdicts that can advance
    # workflow (PASS/GAP/STALE). Internal opinion only — never payment
    # settlement evidence. Fail-open audit: never blocks the check path.
    truth_decisions.record_verdict(check)
    # Silence detection: any activity on a workflow stream refreshes its heartbeat.
    _silence.record(check.workflow_type, check.at)
    # Auto-hold: a confirmed GAP on a money workflow yields a gated hold proposal.
    if _settings.autohold_enabled:
        rec = _recommender.recommend(check)
        if rec is not None:
            _holds.append(rec.to_dict())
            _publisher.publish_envelope(
                build_hold_envelope(rec), correlation_id=rec.correlation_id
            )


def _forecast_and_hold(
    workflow_type: str, observed: List[ObservedEvent]
) -> Optional[GapForecast]:
    """Run predictive assessment + pre-emptive hold for one instance's events."""
    rule = _engine.rule_for(workflow_type)
    if rule is None:
        return None
    forecast = _forecaster.assess(rule, observed)
    if forecast.risk in (RiskLevel.AT_RISK, RiskLevel.LIKELY_GAP):
        _forecasts.append(forecast)
        _publisher.publish_envelope(
            build_forecast_envelope(forecast), correlation_id=forecast.correlation_id
        )
        if _settings.autohold_enabled:
            rec = _recommender.recommend_from_forecast(forecast)
            if rec is not None:
                _holds.append(rec.to_dict())
                _publisher.publish_envelope(
                    build_hold_envelope(rec), correlation_id=rec.correlation_id
                )
    return forecast


async def _silence_sweep_loop() -> None:
    """Periodically evaluate stream liveness and fan out silence transitions."""
    interval = max(5, int(_settings.silence_sweep_seconds))
    while True:
        try:
            await asyncio.sleep(interval)
            for alert in _silence.evaluate():
                _silence_alerts.append(alert.to_dict())
                _publisher.publish_envelope(build_silence_envelope(alert))
        except asyncio.CancelledError:  # pragma: no cover - shutdown path
            raise
        except Exception as exc:  # pragma: no cover - fail-open
            _LOG.error("silence sweep error: %s", exc)


@contextlib.asynccontextmanager
async def _lifespan(_: FastAPI):
    global _consumer, _consumer_task, _silence_task
    _silence_task = asyncio.create_task(_silence_sweep_loop())
    if _settings.consumer_enabled:
        _consumer = StreamConsumer(
            _engine,
            _publisher,
            _settings.service_bus_fqdn,
            _settings.input_topics,
            _settings.input_subscription,
            sweep_interval_seconds=_settings.sweep_interval_seconds,
            on_check=_record_check,
        )
        _consumer_task = asyncio.create_task(_consumer.run())
        _LOG.info(
            "event-compliance consumer started topics=%s subscription=%s",
            ",".join(_settings.input_topics),
            _settings.input_subscription,
        )
    try:
        yield
    finally:
        if _silence_task is not None:
            _silence_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await _silence_task
        if _consumer is not None:
            _consumer.stop()
        if _consumer_task is not None:
            _consumer_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await _consumer_task


app = FastAPI(
    title="KoreNet Event Compliance Monitor", version=VERSION, lifespan=_lifespan
)


class EventIn(BaseModel):
    event_type: str
    correlation_id: str
    occurred_at: str  # ISO 8601, tz-aware


class ReconcileReq(BaseModel):
    workflow_type: str
    events: List[EventIn] = Field(default_factory=list)


class RuleReq(BaseModel):
    workflow_type: str
    required: List[str]
    ordering: List[List[str]] = Field(default_factory=list)
    max_latency_seconds: int = 0
    deadline_seconds: int = 3600


def _parse_dt(s: str) -> datetime:
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail=f"invalid occurred_at: {s!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, object]:
    return {
        "status": "ready",
        "service": SERVICE,
        "executionMode": "read-only/shadow",
        "busConfigured": _settings.bus_configured,
        "consumerEnabled": _settings.consumer_enabled,
        "inputTopics": _settings.input_topics,
        "inputSubscription": _settings.input_subscription,
        "authEnforced": _settings.auth_enforce,
        "workflowRules": sorted(_engine.rules.keys()),
        "phase4": {
            "silenceDetection": True,
            "predictiveGaps": True,
            "autoHoldEnabled": _settings.autohold_enabled,
            "moneyWorkflows": sorted(_recommender.money_workflows),
            "forecastWarnBps": _forecaster.warn_bps,
            "forecastCriticalBps": _forecaster.critical_bps,
        },
    }


@app.post("/api/v1/eventcompliance/reconcile")
def reconcile(req: ReconcileReq, x_correlation_id: Optional[str] = Header(None)):
    if _engine.rule_for(req.workflow_type) is None:
        raise HTTPException(
            status_code=404, detail=f"no rule for workflow_type={req.workflow_type!r}"
        )
    try:
        observed = [
            ObservedEvent(
                event_type=e.event_type,
                correlation_id=e.correlation_id,
                occurred_at=_parse_dt(e.occurred_at),
            )
            for e in req.events
        ]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = _engine.reconcile(req.workflow_type, observed)
    _record_check(result.check)
    _publisher.publish(result.check)
    # Predictive gap detection applies only to still-in-flight (PENDING) instances;
    # terminal GAP holds are already raised by _record_check (avoids double fan-out).
    forecast = None
    if result.check.verdict is Verdict.PENDING:
        forecast = _forecast_and_hold(req.workflow_type, observed)
    return {
        "correlationId": result.check.correlation_id or (x_correlation_id or ""),
        "verdict": result.check.verdict.value,
        "check": result.check.to_dict(),
        "forecast": forecast.to_dict() if forecast is not None else None,
        "fannedOut": result.check.verdict in (Verdict.PASS, Verdict.GAP),
    }


@app.get("/api/v1/eventcompliance/status")
def status() -> Dict[str, object]:
    by_verdict: Dict[str, int] = {}
    for c in _checks:
        by_verdict[c.verdict.value] = by_verdict.get(c.verdict.value, 0) + 1
    return {
        "service": SERVICE,
        "totalChecks": len(_checks),
        "byVerdict": by_verdict,
        "workflowRules": sorted(_engine.rules.keys()),
    }


@app.get("/api/v1/eventcompliance/gaps")
def gaps() -> Dict[str, object]:
    open_gaps = [
        c.to_dict() for c in _checks if c.verdict in (Verdict.GAP, Verdict.STALE)
    ]
    return {"count": len(open_gaps), "gaps": open_gaps}


@app.post("/api/v1/eventcompliance/forecast")
def forecast(req: ReconcileReq, x_correlation_id: Optional[str] = Header(None)):
    """Predictive gap assessment for an in-flight instance (does not record a check)."""
    rule = _engine.rule_for(req.workflow_type)
    if rule is None:
        raise HTTPException(
            status_code=404, detail=f"no rule for workflow_type={req.workflow_type!r}"
        )
    try:
        observed = [
            ObservedEvent(
                event_type=e.event_type,
                correlation_id=e.correlation_id,
                occurred_at=_parse_dt(e.occurred_at),
            )
            for e in req.events
        ]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    fc = _forecast_and_hold(req.workflow_type, observed)
    return {
        "correlationId": (fc.correlation_id if fc else "") or (x_correlation_id or ""),
        "forecast": fc.to_dict() if fc is not None else None,
    }


@app.get("/api/v1/eventcompliance/forecasts")
def forecasts() -> Dict[str, object]:
    items = [f.to_dict() for f in _forecasts]
    return {"count": len(items), "forecasts": items}


@app.get("/api/v1/eventcompliance/silence")
def silence() -> Dict[str, object]:
    snap = _silence.snapshot()
    return {
        "streams": snap.get("streams", {}),
        "alerts": _silence_alerts,
    }


@app.get("/api/v1/eventcompliance/holds")
def holds() -> Dict[str, object]:
    return {
        "count": len(_holds),
        "holds": _holds,
        "executionMode": "recommendation-only/shadow",
    }


@app.get("/api/v1/eventcompliance/dashboard")
def dashboard_json() -> Dict[str, object]:
    return build_summary(_checks, _forecasts, _holds, _silence.snapshot())


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_html() -> HTMLResponse:
    summary = build_summary(_checks, _forecasts, _holds, _silence.snapshot())
    return HTMLResponse(content=render_html(summary))


@app.post("/api/v1/eventcompliance/rules")
def add_rule(req: RuleReq, x_correlation_id: Optional[str] = Header(None)):
    # Gated: mutating expectation rules requires an operator-confirmed runbook.
    raise HTTPException(
        status_code=403,
        detail={
            "error": "gated",
            "runbookId": "RB-EVENTCOMPLIANCE-RULE-UPDATE-001",
            "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-EVENTCOMPLIANCE-RULE-UPDATE-001",
            "note": "Expectation-rule changes are versioned + gated; apply via runbook-executor.",
        },
    )

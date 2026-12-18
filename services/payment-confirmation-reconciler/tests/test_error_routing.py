"""Structured error routing and operational alert tests."""

from __future__ import annotations

import dataclasses
import json

import pcr.events as events
from pcr.config import Settings


def test_emit_error_has_required_fields_and_attempts_eventbus_before_teams(
    monkeypatch, caplog
):
    order = []
    captured = {}

    def fake_publish(settings, topic, envelope):
        order.append("eventbus")
        captured.update(envelope)
        return True, ""

    def fake_teams(settings, envelope):
        order.append("teams")
        assert envelope == captured
        return True, ""

    monkeypatch.setattr(events, "_publish", fake_publish)
    monkeypatch.setattr(events, "send_teams_alert", fake_teams)

    events.emit_error(
        dataclasses.replace(Settings(), teams_webhook_url="https://teams.invalid"),
        code="TEST_FAILURE",
        message="failed visibly",
        correlation_id="correlation-1",
        causation_id="causation-1",
    )

    assert order == ["eventbus", "teams"]
    assert {
        "correlationId",
        "causationId",
        "severity",
        "timestamp",
        "component",
        "errorCode",
    } <= captured.keys()
    assert captured["errorCode"] == "TEST_FAILURE"


def test_emit_error_audits_eventbus_and_teams_delivery_failures(monkeypatch, caplog):
    monkeypatch.setattr(events, "_publish", lambda *_args: (False, "bus down"))
    monkeypatch.setattr(
        events, "send_teams_alert", lambda *_args: (False, "teams down")
    )

    events.emit_error(
        Settings(),
        code="PRIMARY_FAILURE",
        message="primary failed",
        correlation_id="correlation-2",
    )

    records = [json.loads(record.message) for record in caplog.records]
    codes = [record.get("errorCode") for record in records]
    assert codes == [
        "PRIMARY_FAILURE",
        "EVENTBUS_ERROR_DELIVERY_FAILED",
        "TEAMS_ALERT_DELIVERY_FAILED",
    ]
    for record in records:
        assert {
            "correlationId",
            "causationId",
            "severity",
            "timestamp",
            "component",
            "errorCode",
        } <= record.keys()

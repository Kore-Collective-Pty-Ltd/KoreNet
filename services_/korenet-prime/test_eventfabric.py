"""Real-Time Event Fabric tests — envelope, routing, validation, fan-out."""

from __future__ import annotations

import json
import logging

import pytest

import eventfabric as ef


def test_route_topic_maps_doctrine_categories():
    assert ef.route_topic("payment") == "korenet-payment-errors"
    assert ef.route_topic("settlement") == "korenet-settlement-errors"
    assert ef.route_topic("compliance") == "korenet-compliance-errors"
    assert ef.route_topic("infra") == "korenet-infrastructure-errors"
    assert ef.route_topic("vault") == "korenet-vault-errors"
    assert ef.route_topic("auth") == "korenet-vault-errors"
    # Unknown category is fail-closed to infrastructure.
    assert ef.route_topic("wibble") == "korenet-infrastructure-errors"


def test_build_envelope_has_required_fields():
    env = ef.build_envelope(
        event_type="korenet_prime.test",
        correlation_id="cid-1",
        source="korenet-prime",
        payload={"foo": "bar"},
        severity="HIGH",
        causation_id="cause-1",
    )
    assert env["eventType"] == "korenet_prime.test"
    assert env["correlationId"] == "cid-1"
    assert env["source"] == "korenet-prime"
    assert env["severity"] == "HIGH"
    assert env["causationId"] == "cause-1"
    assert env["foo"] == "bar"
    assert env["schemaVersion"] == "1.0"
    assert "timestamp" in env


@pytest.mark.parametrize(
    "kwargs",
    [
        {"event_type": "", "correlation_id": "c", "source": "s"},
        {"event_type": "e", "correlation_id": "", "source": "s"},
        {"event_type": "e", "correlation_id": "c", "source": ""},
        {"event_type": "e", "correlation_id": "c", "source": "s", "severity": "BOGUS"},
    ],
)
def test_build_envelope_fail_closed_on_bad_input(kwargs):
    with pytest.raises(ef.EventValidationError):
        ef.build_envelope(**kwargs)


def test_publisher_stdout_only_when_no_cloud_env(monkeypatch):
    for var in (
        "SERVICE_BUS_NAMESPACE_FQDN",
        "EVENT_HUB_FQDN",
        "EVENT_HUB_NAME",
        "EVENT_GRID_ENDPOINT",
    ):
        monkeypatch.delenv(var, raising=False)
    pub = ef.EventPublisher(service="korenet-prime", version="1.0.0")
    assert pub.describe_sinks() == ["stdout"]


def test_publisher_emits_wrapper_to_stdout(caplog):
    pub = ef.EventPublisher(service="korenet-prime", version="9.9.9")
    with caplog.at_level(logging.INFO, logger="korenet-prime"):
        env = pub.emit("korenet_prime.emit.test", "cid-xyz", {"k": "v"}, "MEDIUM")
    assert env["correlationId"] == "cid-xyz"
    # The stdout record is a JSON wrapper carrying the envelope.
    records = [r.getMessage() for r in caplog.records]
    parsed = [json.loads(m) for m in records if m.startswith("{")]
    wrappers = [p for p in parsed if p.get("service") == "korenet-prime"]
    assert wrappers, "expected a wrapper record on stdout"
    w = wrappers[-1]
    assert w["version"] == "9.9.9"
    assert w["korenet_event"]["eventType"] == "korenet_prime.emit.test"
    assert w["korenet_event"]["severity"] == "MEDIUM"


def test_new_correlation_id_is_unique():
    assert ef.new_correlation_id() != ef.new_correlation_id()

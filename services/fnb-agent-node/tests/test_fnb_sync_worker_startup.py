"""Dependency-gating tests for the FNB ledger-sync worker startup path."""

from __future__ import annotations

import os
import sys

import pytest

for _name in (
    "app",
    "config",
    "eventbus",
    "peer",
    "probe",
    "readiness",
    "schemas",
    "shadow_ledger",
    "states",
    "handshake",
    "sync_worker",
):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import sync_worker  # noqa: E402


class _Pub:
    def __init__(self, enabled, reachable=True):
        self._enabled = enabled
        self._reachable = reachable

    def enabled(self):
        return self._enabled

    def verify(self):
        return (self._reachable, "ok" if self._reachable else "unreachable")


class _Store:
    def __init__(self, configured):
        self._configured = configured

    def configured(self):
        return self._configured

    def verify(self):
        return self._configured, "canonical ledger unavailable"


def test_all_dependencies_present_yields_no_gaps():
    assert sync_worker._dependency_gaps(_Pub(True), _Store(True), _Store(True)) == []


def test_each_missing_dependency_is_named_individually():
    gaps = sync_worker._dependency_gaps(_Pub(False), _Store(False), _Store(False))
    assert len(gaps) == 3
    joined = " ".join(gaps)
    assert "Service Bus" in joined
    assert "shadow ledger" in joined
    assert "primary ledger" in joined


def test_partial_provisioning_still_blocks_consumption():
    """Service Bus alone is not enough — a worker that consumed without a
    datastore would acknowledge bank events it cannot record."""
    assert sync_worker._dependency_gaps(_Pub(True), _Store(False), _Store(False))


def test_poison_threshold_matches_the_subscription_max_delivery_count():
    """The subscription is provisioned with maxDeliveryCount=5. If the worker's
    threshold exceeded it, the broker would dead-letter first and the worker's
    own poison handling would never run."""
    assert sync_worker.MAX_DELIVERY_ATTEMPTS == 5


def test_readiness_requires_a_recent_positive_marker(tmp_path, monkeypatch):
    marker = tmp_path / "ready.json"
    monkeypatch.setattr(sync_worker, "_readiness_path", lambda: marker)
    monkeypatch.setattr(sync_worker.time, "time", lambda: 1000)
    assert sync_worker.is_ready() is False
    sync_worker._set_ready(True)
    assert sync_worker.is_ready() is True
    assert not marker.with_suffix(".pending").exists()
    monkeypatch.setattr(sync_worker.time, "time", lambda: 1091)
    assert sync_worker.is_ready() is False
    sync_worker._set_ready(False)
    assert not marker.exists()


@pytest.mark.parametrize(
    "body",
    [
        "not-json",
        "[]",
        "null",
        "{}",
        '{"ready": false, "updatedAt": 1000}',
        '{"ready": true, "updatedAt": true}',
        '{"ready": true, "updatedAt": 1001}',
        '{"ready": true, "updatedAt": "1000"}',
    ],
)
def test_invalid_readiness_is_not_ready(tmp_path, monkeypatch, body):
    marker = tmp_path / "ready.json"
    marker.write_text(body, encoding="utf-8")
    monkeypatch.setattr(sync_worker, "_readiness_path", lambda: marker)
    monkeypatch.setattr(sync_worker.time, "time", lambda: 1000)
    assert sync_worker.is_ready() is False


def test_receive_failure_clears_readiness_before_retry(tmp_path, monkeypatch):
    marker = tmp_path / "ready.json"
    monkeypatch.setattr(sync_worker, "_readiness_path", lambda: marker)
    publisher_errors = []

    class Publisher:
        def __init__(self, *args, **kwargs):
            pass

        def publish_error(self, **kwargs):
            publisher_errors.append(kwargs)

    class StopRetry(BaseException):
        pass

    class Configuration:
        service_bus_namespace = "synthetic.servicebus.windows.net"
        service_bus_subscription = "fnb-ledger-sync"

    def consume(*args):
        assert not sync_worker.is_ready()
        sync_worker._set_ready(True)
        raise RuntimeError("synthetic receiver failure")

    def retry(*args):
        assert not sync_worker.is_ready()
        raise StopRetry()

    monkeypatch.setattr(sync_worker, "EventPublisher", Publisher)
    monkeypatch.setattr(sync_worker, "_dependency_gaps", lambda *args: [])
    monkeypatch.setattr(sync_worker, "_consume", consume)
    monkeypatch.setattr(sync_worker.time, "sleep", retry)
    sync_worker._set_ready(True)
    with pytest.raises(StopRetry):
        sync_worker.run(Configuration())
    assert publisher_errors[0]["error_code"] == "FNB_SYNC_RECEIVE_LOOP_FAILED"


def test_sustained_dependency_outage_exits_for_pod_restart(monkeypatch):
    """An unready pod is never restarted by Kubernetes. A dependency gap that
    outlasts DEPENDENCY_WAIT_LIMIT_S must exit non-zero so the kubelet replaces
    the wedged process instead of leaving it unready forever."""
    publisher_errors = []

    class Publisher:
        def __init__(self, *args, **kwargs):
            pass

        def publish_error(self, **kwargs):
            publisher_errors.append(kwargs)

    class Configuration:
        service_bus_namespace = "synthetic.servicebus.windows.net"
        service_bus_subscription = "fnb-ledger-sync"

    monkeypatch.setattr(sync_worker, "EventPublisher", Publisher)
    monkeypatch.setattr(
        sync_worker, "_dependency_gaps", lambda *args: ["synthetic gap"]
    )
    monkeypatch.setattr(sync_worker, "DEPENDENCY_WAIT_LIMIT_S", 0)
    monkeypatch.setattr(
        sync_worker,
        "_consume",
        lambda *args: pytest.fail("must not consume while dependencies are unmet"),
    )

    assert sync_worker.run(Configuration()) == 1
    assert publisher_errors[0]["error_code"].endswith(
        "SYNC_DEPENDENCY_WAIT_EXCEEDED"
    )


def test_worker_manifest_uses_functional_readiness():
    from pathlib import Path

    import yaml

    manifest = yaml.safe_load((Path(SERVICE_DIR) / "k8s-sync-worker.yaml").read_text())
    container = manifest["spec"]["template"]["spec"]["containers"][0]
    # The probe must check the worker's durable ready-marker — an inline stdlib
    # script (importing sync_worker was too slow under the CPU limit) that reads
    # <bank>-ledger-sync-ready.json and fails unless it is fresh.
    cmd = container["readinessProbe"]["exec"]["command"]
    assert cmd[0] == "python" and cmd[1] == "-c"
    script = cmd[2]
    assert "ledger-sync-ready.json" in script
    assert "updatedAt" in script
    assert 'm.get("ready") is True' in script

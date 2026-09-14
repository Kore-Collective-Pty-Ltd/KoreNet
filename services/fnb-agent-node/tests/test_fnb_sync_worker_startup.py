"""Dependency-gating tests for the FNB ledger-sync worker startup path."""

from __future__ import annotations

import os
import sys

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

"""The worker's dependency gate must verify connectivity, not just configuration."""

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
    def __init__(self, enabled=True, reachable=True):
        self._enabled = enabled
        self._reachable = reachable
        self.verify_calls = 0

    def enabled(self):
        return self._enabled

    def verify(self):
        self.verify_calls += 1
        if self._reachable:
            return True, "AMQP link established"
        return False, "Service Bus unreachable: ClientAuthenticationError: token failed"


class _Store:
    def __init__(self, configured=True):
        self._configured = configured

    def configured(self):
        return self._configured

    def verify(self):
        return self._configured, "canonical ledger unavailable"


def test_gate_verifies_connectivity_not_just_configuration():
    """enabled() is true as soon as a namespace is set and the SDK imports. That
    state previously passed the gate and then crash-looped on a failed token
    exchange."""
    pub = _Pub(enabled=True, reachable=False)
    gaps = sync_worker._dependency_gaps(pub, _Store(), _Store())
    assert pub.verify_calls == 1
    assert any("unreachable" in g for g in gaps)


def test_reachable_service_bus_with_datastores_yields_no_gaps():
    assert sync_worker._dependency_gaps(_Pub(), _Store(), _Store()) == []


def test_unconfigured_service_bus_is_not_probed():
    pub = _Pub(enabled=False)
    gaps = sync_worker._dependency_gaps(pub, _Store(), _Store())
    assert pub.verify_calls == 0
    assert any("not configured" in g for g in gaps)


def test_each_missing_datastore_is_named():
    gaps = sync_worker._dependency_gaps(_Pub(), _Store(False), _Store(False))
    joined = " ".join(gaps)
    assert "shadow ledger" in joined
    assert "primary ledger" in joined


def test_configured_but_unreadable_canonical_ledger_blocks_consumption():
    class UnreadablePrimary(_Store):
        def verify(self):
            return (
                False,
                "canonical ledger dependency unavailable: InsufficientPrivilege",
            )

    gaps = sync_worker._dependency_gaps(_Pub(), _Store(), UnreadablePrimary())
    assert gaps == ["canonical ledger dependency unavailable: InsufficientPrivilege"]


def test_gate_detail_is_truncated_so_a_credential_dump_cannot_flood_the_log():
    """DefaultAzureCredential failures are ~2KB of chained output; the gate
    reports one line."""

    class _Verbose(_Pub):
        def verify(self):
            self.verify_calls += 1
            return False, "line one\n" + ("x" * 5000)

    gaps = sync_worker._dependency_gaps(_Verbose(), _Store(), _Store())
    assert len(gaps[0]) < 220

import os
import sys
from copy import deepcopy
from threading import Lock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf.durable_outbox import DurableLedgerOutbox
from pcf.state_mssql import StateConflict


class Store:
    def __init__(self, rows=None, tenant="synthetic-tenant", history=None):
        self.rows = rows if rows is not None else {}
        self.history = history if history is not None else {}
        self.tenant_id = tenant
        self.lock = Lock()
        self.fail = False
        self.ready = True

    def assert_ready(self):
        if not self.ready:
            raise RuntimeError("synthetic schema unavailable")

    def load(self, domain, identity):
        with self.lock:
            return deepcopy(self.rows.get((self.tenant_id, domain, identity)))

    def load_operation(self, domain, operation_id, record_id):
        with self.lock:
            row = self.history.get((self.tenant_id, domain, operation_id))
            if row is not None and row[0] != record_id:
                raise StateConflict("Operation ID reused for another state record")
            return deepcopy(row[1:]) if row is not None else None

    def record_items(self, domain):
        return [
            (key[2], version, deepcopy(payload))
            for key, (version, payload) in self.rows.items()
            if key[:2] == (self.tenant_id, domain)
        ]

    def outbox_items(self, limit=500, now=None, domain="LEDGER_OUTBOX"):
        items = [
            item
            for item in self.record_items(domain)
            if item[2]["status"] not in ("DELIVERED", "DEAD_LETTERED")
            and (
                now is None
                or (item[2]["nextAttemptAt"] <= now and item[2]["leaseUntil"] <= now)
            )
        ]
        return sorted(items, key=lambda item: (item[2]["createdAt"], item[0]))[:limit]

    def outbox_counts(self, domain="LEDGER_OUTBOX"):
        counts = {}
        for _, _, record in self.record_items(domain):
            counts[record["status"]] = counts.get(record["status"], 0) + 1
        return counts

    def save(
        self,
        domain,
        identity,
        payload,
        *,
        expected_version,
        operation_id,
        correlation_id,
    ):
        assert (
            domain in ("LEDGER_OUTBOX", "LEDGER_INBOX", "LEDGER_BALANCE_OBSERVATION")
            and operation_id
            and correlation_id
        )
        if self.fail:
            raise RuntimeError("synthetic persistence unavailable")
        with self.lock:
            operation = (self.tenant_id, domain, operation_id)
            if operation in self.history:
                prior_id, prior_version, prior_payload = self.history[operation]
                if prior_id != identity or prior_payload != payload:
                    raise StateConflict("Operation ID reused with different state")
                return prior_version
            key = (self.tenant_id, domain, identity)
            previous = self.rows.get(key, (0, None))[0]
            if previous != expected_version:
                raise StateConflict("synthetic competing writer")
            self.rows[key] = (previous + 1, deepcopy(payload))
            self.history[operation] = (identity, previous + 1, deepcopy(payload))
            return previous + 1


class Client:
    def __init__(self, action=None):
        self.messages = []
        self.action = action

    def get_topic_sender(self, topic, **kwargs):
        client = self

        class Sender:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def send_messages(self, message, **options):
                if client.action:
                    client.action()
                client.messages.append((topic, message))

        return Sender()


@pytest.fixture
def setup(monkeypatch):
    from types import ModuleType

    monkeypatch.delenv("SERVICE_BUS_FQDN", raising=False)
    monkeypatch.delenv("SERVICE_BUS_CONNECTION_STRING", raising=False)
    bus = ModuleType("azure.servicebus")

    class Message:
        def __init__(self, body, **metadata):
            self.body = body
            self.metadata = metadata

    bus.ServiceBusMessage = Message
    monkeypatch.setitem(sys.modules, "azure.servicebus", bus)
    now, errors = [1000.0], []
    store = Store()

    def create(selected=None, **options):
        outbox = DurableLedgerOutbox(
            lambda: selected or store, clock=lambda: now[0], **options
        )
        outbox.report_infrastructure_error = lambda *args: errors.append(args)
        return outbox

    return store, now, errors, create


def enqueue(outbox, identity="synthetic-notification"):
    return outbox.enqueue(
        "ledger.entry.detected",
        {"fact": "synthetic"},
        idempotency_key=identity,
        correlation_id="synthetic-correlation",
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("body", {"fact": "different"}),
        ("correlation", "different-correlation"),
    ],
)
def test_duplicate_identity_rejects_conflicting_notification(setup, field, value):
    store, _, _, create = setup
    identity = enqueue(create())
    args = {
        "event": "ledger.entry.detected",
        "body": {"fact": "synthetic"},
        "correlation": "synthetic-correlation",
    }
    args[field] = value
    with pytest.raises(StateConflict, match="different notification"):
        create().enqueue(
            args["event"],
            args["body"],
            idempotency_key="synthetic-notification",
            correlation_id=args["correlation"],
        )
    assert create().pending()[0]["messageId"] == identity


def test_persisted_pending_and_delivered_deduplication_survive_recreation(setup):
    store, _, _, create = setup
    identity = enqueue(create())
    restarted = create(Store(store.rows))
    assert restarted.pending()[0]["messageId"] == identity
    assert enqueue(restarted) is None
    restarted._client = Client()
    assert restarted.flush()["delivered"] == 1
    assert create(Store(store.rows)).pending() == []
    assert enqueue(create(Store(store.rows))) is None
    assert create().stats()["byStatus"] == {"DELIVERED": 1}


def test_persist_failure_never_claims_enqueue_success(setup):
    store, _, _, create = setup
    store.fail = True
    with pytest.raises(RuntimeError, match="persistence unavailable"):
        enqueue(create())
    assert not store.rows


def test_unconfigured_transport_retains_pending_without_claiming_attempt(setup):
    _, _, _, create = setup
    outbox = create()
    enqueue(outbox)
    assert outbox.flush()["delivered"] == 0
    assert outbox.pending()[0]["attempts"] == 0


def test_backoff_and_dead_letter_survive_recreation(setup):
    store, now, errors, create = setup

    def reject():
        raise RuntimeError("synthetic private broker details")

    outbox = create(max_attempts=2)
    enqueue(outbox)
    outbox._client = Client(reject)
    assert outbox.flush()["failed"] == 1
    restarted = create(Store(store.rows), max_attempts=2)
    restarted._client = Client(reject)
    assert restarted.flush()["failed"] == 0
    now[0] += 1
    assert restarted.flush()["failed"] == 1
    assert create().stats()["byStatus"] == {"DEAD_LETTERED": 1}
    assert any(code == "PCF_OUTBOX_DEAD_LETTERED" for code, _ in errors)
    assert "private broker" not in str(store.rows)


def test_competing_worker_cannot_send_while_claim_is_leased(setup):
    _, _, _, create = setup
    first, second = create(), create()
    enqueue(first)
    second._client = Client()
    first._client = Client(lambda: second.flush())
    assert first.flush()["delivered"] == 1
    assert len(first._client.messages) == 1
    assert second._client.messages == []


def test_expired_inflight_claim_is_recovered_with_same_message_id(setup):
    store, now, _, create = setup
    outbox = create()
    identity = enqueue(outbox)
    version, record = store.load(outbox.DOMAIN, identity)
    record.update(status="IN_FLIGHT", attempts=1, leaseUntil=now[0] + 60)
    store.save(
        outbox.DOMAIN,
        identity,
        record,
        expected_version=version,
        operation_id="synthetic-claim",
        correlation_id="synthetic-correlation",
    )
    restarted = create(Store(store.rows))
    restarted._client = Client()
    assert restarted.flush()["delivered"] == 0
    now[0] += 61
    assert restarted.flush()["delivered"] == 1
    assert restarted._client.messages[0][1].metadata["message_id"] == identity


def test_ack_commit_failure_does_not_report_delivered_or_lose_pending(setup):
    store, now, _, create = setup
    outbox = create()
    enqueue(outbox)
    outbox._client = Client(lambda: setattr(store, "fail", True))
    with pytest.raises(RuntimeError, match="persistence unavailable"):
        outbox.flush()
    assert create().stats()["byStatus"] == {"IN_FLIGHT": 1}
    store.fail = False
    now[0] += 61
    recovered = create(Store(store.rows))
    recovered._client = Client()
    assert recovered.flush()["delivered"] == 1


def test_tenant_isolation_uses_storage_scope_not_payload(setup):
    store, _, _, create = setup
    enqueue(create())
    other = create(Store(store.rows, tenant="other-synthetic-tenant"))
    assert other.pending() == []
    assert enqueue(other)
    assert len(store.rows) == 2


def test_required_metadata_is_persisted_and_not_overridden_by_body(setup):
    import json

    _, _, _, create = setup
    outbox = create()
    outbox.enqueue(
        "ledger.entry.detected",
        {"eventType": "payment.final"},
        idempotency_key="synthetic-cause",
        correlation_id="synthetic-correlation",
    )
    outbox._client = Client()
    outbox.flush()
    body = json.loads(outbox._client.messages[0][1].body)
    assert body["eventType"] == "ledger.entry.detected"
    assert body["correlationId"] == "synthetic-correlation"
    assert body["causationId"] == "synthetic-cause"
    assert body["timestampUtc"]


def test_stale_snapshot_loses_claim_without_sending(setup):
    _, _, _, create = setup
    first, stale = create(), create()
    enqueue(first)
    snapshot = stale._items()
    first._client = Client()
    assert first.flush()["delivered"] == 1
    stale._items = lambda **kwargs: snapshot
    stale._client = Client()
    result = stale.flush()
    assert result["conflicts"] == 1
    assert result["delivered"] == 0
    assert not stale._client.messages


def test_crash_on_last_attempt_is_dead_lettered_after_lease_expiry(setup):
    store, now, errors, create = setup
    outbox = create(max_attempts=1)
    identity = enqueue(outbox)
    version, record = store.load(outbox.DOMAIN, identity)
    record.update(status="IN_FLIGHT", attempts=1, leaseUntil=now[0] + 60)
    store.save(
        outbox.DOMAIN,
        identity,
        record,
        expected_version=version,
        operation_id="synthetic-last-claim",
        correlation_id="synthetic-correlation",
    )
    now[0] += 61
    outbox._client = Client()
    assert outbox.flush()["delivered"] == 0
    assert not outbox._client.messages
    assert outbox.stats()["byStatus"] == {"DEAD_LETTERED": 1}
    assert ("PCF_OUTBOX_DEAD_LETTERED", "synthetic-correlation") in errors


@pytest.mark.parametrize(
    "options",
    [
        {"max_attempts": 0},
        {"lease_seconds": 15},
        {"send_timeout": 0},
        {"retry_base": 0},
        {"retry_max": 0},
    ],
)
def test_invalid_retry_configuration_is_rejected_before_startup(setup, options):
    _, _, _, create = setup
    with pytest.raises(ValueError, match="configuration"):
        create(**options)


def test_recovery_worker_delivers_persisted_pending_and_stops(setup):
    from threading import Event

    _, _, _, create = setup
    outbox = create()
    enqueue(outbox)
    accepted = Event()
    outbox._client = Client(accepted.set)
    outbox.start()
    try:
        assert accepted.wait(timeout=2)
    finally:
        outbox.stop()
    assert not outbox._worker.is_alive()
    assert outbox.stats()["byStatus"] == {"DELIVERED": 1}


def test_unavailable_schema_does_not_start_recovery_worker(setup):
    store, _, _, create = setup
    store.ready = False
    outbox = create()
    with pytest.raises(RuntimeError, match="schema unavailable"):
        outbox.start()
    assert outbox._worker is None

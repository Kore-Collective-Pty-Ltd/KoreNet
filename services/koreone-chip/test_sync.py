"""Offline event delivery checks; no bank, SQL or Service Bus is contacted."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from chip_domain import Chip, ChipError
from chip_store import EventPublisher, EventStore, Repository


@pytest.fixture
def store(monkeypatch):
    for name in ("KORENET_SQL_CONNECTION_STRING", "SQL_CONNECTION_STRING", "KORENET_PG_CONNECTION_STRING",
                 "SERVICE_BUS_NAMESPACE_FQDN"):
        monkeypatch.delenv(name, raising=False)
    return EventStore()


class Publisher:
    topics = ["cards", "ledger", "mesh"]
    configured = True

    def __init__(self):
        self.failed = {"ledger"}
        self.sent = []

    def publish(self, event, topic):
        if topic in self.failed:
            return False
        self.sent.append((event.event_id, topic))
        return True


def test_all_events_fan_out_retry_and_preserve_order(store):
    publisher = Publisher()
    repo = Repository(store, publisher, Chip.rehydrate)
    chip, provision = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                                    correlation_id="corr")
    repo.save_new(chip.aggregate_id, [provision])
    suspended = chip.add_security_domain(sd_id="ISD", aid="A000000151000000",
                                         role="issuer", correlation_id="corr")
    repo.append(chip.aggregate_id, [suspended], 1)
    status = repo.sync_status(chip.aggregate_id)
    assert status["deliveryState"] == "PENDING"
    assert status["topics"]["ledger"] == {"total": 2, "pending": 2}
    assert status["topics"]["mesh"]["pending"] == 0
    publisher.failed.clear()
    repo.flush()
    assert publisher.sent[-2:] == [(provision.event_id, "ledger"), (suspended.event_id, "ledger")]
    repo.flush()
    assert len(publisher.sent) == 6
    assert repo.sync_status(chip.aggregate_id)["deliveryState"] == "BROKER_ACCEPTED"
    assert repo.sync_status(chip.aggregate_id)["consumerApplicationState"] == "UNKNOWN"


def test_unconfigured_transport_keeps_events_pending(store, monkeypatch):
    publisher = EventPublisher()
    repo = Repository(store, publisher, Chip.rehydrate)
    chip, event = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                                correlation_id="corr")
    repo.save_new(chip.aggregate_id, [event])
    repo.flush()
    assert repo.sync_status(chip.aggregate_id)["transport"] == "UNCONFIGURED"
    assert all(row["pending"] == 1 for row in repo.sync_status(chip.aggregate_id)["topics"].values())
    monkeypatch.setenv("KORECHIP_MESH_TOPIC", "")
    with pytest.raises(ChipError):
        EventPublisher()


def test_message_identity_and_correlation_survive_retries(store, monkeypatch):
    messages = []
    monkeypatch.setitem(sys.modules, "azure.servicebus", SimpleNamespace(
        ServiceBusMessage=lambda body, **kwargs: (json.loads(body), kwargs)))
    publisher = EventPublisher()
    publisher._sb_fqdn = "offline"
    publisher._senders = {
        topic: SimpleNamespace(send_messages=messages.append) for topic in publisher.topics
    }
    _, event = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                              correlation_id="corr")
    assert publisher.publish(event, publisher.topics[1])
    assert publisher.publish(event, publisher.topics[1])
    assert messages[0] == messages[1]
    envelope, headers = messages[0]
    assert headers["message_id"] == event.event_id
    assert headers["subject"] == event.event_type
    assert headers["correlation_id"] == "corr"
    assert envelope["causationId"] == event.event_id
    assert envelope["timestampUtc"] == event.occurred_at.isoformat()


def test_receipt_failure_keeps_committed_event_replayable(store, monkeypatch):
    publisher = Publisher()
    publisher.failed.clear()
    repo = Repository(store, publisher, Chip.rehydrate)
    chip, event = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                                correlation_id="corr")
    delivered = store.delivered

    def fail_receipt(event, topic):
        raise ChipError("receipt unavailable")

    monkeypatch.setattr(store, "delivered", fail_receipt)
    with pytest.raises(ChipError):
        repo.save_new(chip.aggregate_id, [event])
    assert store.load(chip.aggregate_id) == [event]
    monkeypatch.setattr(store, "delivered", delivered)
    repo.flush()
    assert publisher.sent[:2] == [(event.event_id, "cards"), (event.event_id, "cards")]
    assert repo.sync_status(chip.aggregate_id)["deliveryState"] == "BROKER_ACCEPTED"


def test_attestation_event_replays_to_every_topic(store):
    publisher = Publisher()
    publisher.failed.clear()
    repo = Repository(store, publisher, Chip.rehydrate)
    chip, provision = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                                    correlation_id="corr")
    repo.save_new(chip.aggregate_id, [provision])
    attestation = chip.attest(lick_anchor="LICK-FIXTURE", algorithm="RS256",
                              signature="fixture", payload_hash="a" * 64, mode="software-dev",
                              correlation_id="corr")
    repo.append(chip.aggregate_id, [attestation], 1)
    assert {(event_id, topic) for event_id, topic in publisher.sent if event_id == attestation.event_id} == {
        (attestation.event_id, topic) for topic in publisher.topics
    }
    assert repo.load(chip.aggregate_id).attestation["payloadHash"] == "a" * 64


def test_sql_receipts_are_restart_safe_and_idempotent(monkeypatch):
    chip, event = Chip.provision(eid="8" * 32, kore_id="KORE-ID-ABC123DEF456",
                                correlation_id="corr")
    receipts = set()
    queries = []

    class Cursor:
        def execute(self, sql, params=()):
            queries.append((sql, params))
            self.sql, self.params = sql, params
            if sql.startswith("INSERT INTO dbo.chip_event_deliveries"):
                receipts.add((params[0], params[1]))

        def fetchall(self):
            topic = self.params[1]
            return [] if (event.event_id, topic) in receipts else [(json.dumps(event.envelope()),)]

        def close(self):
            pass

    class Connection:
        def cursor(self):
            return Cursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=lambda *a, **k: Connection()))
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=offline;Database=fixture")
    first = EventStore()
    assert first.pending("ledger") == [event]
    first.delivered(event, "ledger")
    restarted = EventStore()
    assert restarted.pending("ledger") == []
    assert restarted.pending("mesh") == [event]
    restarted.delivered(event, "ledger")
    assert len(receipts) == 1
    assert any("UPDLOCK, HOLDLOCK" in sql for sql, _ in queries)

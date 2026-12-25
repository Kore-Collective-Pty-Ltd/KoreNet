from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import json
import math
import threading
import time
from uuid import uuid4

from .events import LEDGER_LIVE_EVENTS, LEDGER_TOPICS, LedgerOutbox, ledger_message_id
from .state_mssql import StateConflict


class DurableLedgerOutbox(LedgerOutbox):
    DOMAIN = "LEDGER_OUTBOX"
    ERROR_PREFIX = "PCF_OUTBOX"

    def __init__(
        self,
        store_factory,
        *,
        clock=time.time,
        max_attempts=10,
        lease_seconds=60,
        send_timeout=15,
        retry_base=1,
        retry_max=300,
    ):
        if (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or not 1 <= max_attempts <= 100
            or any(
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                or value <= 0
                for value in (lease_seconds, send_timeout, retry_base, retry_max)
            )
            or send_timeout <= 0
            or lease_seconds <= send_timeout
            or retry_base <= 0
            or retry_max < retry_base
        ):
            raise ValueError("Invalid durable outbox retry/lease configuration")
        super().__init__()
        self._store_factory = store_factory
        self._clock = clock
        self._max_attempts = max_attempts
        self._lease_seconds = lease_seconds
        self._send_timeout = send_timeout
        self._retry_base = retry_base
        self._retry_max = retry_max
        self._stop = threading.Event()
        self._worker = None

    def assert_durable_ready(self):
        self._store_factory().assert_ready()
        self._items()

    def _items(self, limit=500, now=None):
        items = self._store_factory().outbox_items(
            limit=limit, now=now, domain=self.DOMAIN
        )
        for identity, version, record in items:
            if (
                identity != record.get("messageId")
                or version < 1
                or record.get("eventName") not in LEDGER_LIVE_EVENTS
                or record.get("topic")
                != LEDGER_TOPICS[record["eventName"].split(".", 1)[0]]
                or record.get("status")
                not in ("PENDING", "IN_FLIGHT", "DELIVERED", "DEAD_LETTERED")
                or not isinstance(record.get("attempts"), int)
                or record["attempts"] < 0
                or not record.get("correlationId")
                or not isinstance(record.get("body"), dict)
                or any(
                    not isinstance(record.get(key), (int, float))
                    or isinstance(record[key], bool)
                    or not math.isfinite(record[key])
                    or record[key] < 0
                    for key in ("createdAt", "nextAttemptAt", "leaseUntil")
                )
            ):
                raise RuntimeError("Durable outbox record integrity mismatch")
        return items

    def _validate_duplicate(self, existing, event_name, correlation_id, body):
        original = deepcopy(existing.get("body") or {})
        original.pop("eventType", None)
        original.pop("correlationId", None)
        original.pop("causationId", None)
        original.pop("timestampUtc", None)
        if (
            existing.get("eventName") != event_name
            or existing.get("correlationId")
            != (correlation_id or existing.get("messageId"))
            or original != deepcopy(body or {})
        ):
            raise StateConflict(
                "Ledger outbox idempotency key reused with different notification"
            )

    def _save(self, record, version):
        return self._store_factory().save(
            self.DOMAIN,
            record["messageId"],
            record,
            expected_version=version,
            operation_id=str(uuid4()),
            correlation_id=record["correlationId"],
        )

    def enqueue(self, event_name, body, *, idempotency_key, correlation_id):
        if event_name not in LEDGER_LIVE_EVENTS or not idempotency_key:
            raise ValueError("Invalid ledger outbox event identity")
        identity = ledger_message_id(event_name, idempotency_key)
        store = self._store_factory()
        existing = store.load(self.DOMAIN, identity)
        if existing:
            self._validate_duplicate(existing[1], event_name, correlation_id, body)
            return None
        correlation = correlation_id or identity
        now = self._clock()
        payload = deepcopy(body)
        payload.update(
            eventType=event_name,
            correlationId=correlation,
            causationId=payload.get("causationId") or idempotency_key,
            timestampUtc=datetime.fromtimestamp(now, timezone.utc).isoformat(),
        )
        record = {
            "messageId": identity,
            "eventName": event_name,
            "topic": LEDGER_TOPICS[event_name.split(".", 1)[0]],
            "correlationId": correlation,
            "body": payload,
            "status": "PENDING",
            "attempts": 0,
            "createdAt": now,
            "nextAttemptAt": now,
            "leaseUntil": 0,
        }
        try:
            self._save(record, 0)
        except StateConflict:
            if store.load(self.DOMAIN, identity) is None:
                raise
            return None
        return identity

    def pending(self):
        return [
            deepcopy(record)
            for _, _, record in self._items()
            if record["status"] in ("PENDING", "IN_FLIGHT")
        ]

    def _dead_letter(self, record, version):
        record.update(status="DEAD_LETTERED", leaseUntil=0)
        self._save(record, version)
        self.report_infrastructure_error(
            f"{self.ERROR_PREFIX}_DEAD_LETTERED", record["correlationId"]
        )

    def _can_deliver(self):
        return self._client is not None

    def _deliver(self, record):
        from azure.servicebus import ServiceBusMessage

        with self._client.get_topic_sender(
            record["topic"], socket_timeout=self._send_timeout
        ) as sender:
            sender.send_messages(
                ServiceBusMessage(
                    json.dumps(record["body"], default=str),
                    message_id=record["messageId"],
                    correlation_id=record["correlationId"],
                    subject=record["eventName"],
                ),
                timeout=self._send_timeout,
            )

    def flush(self, limit=500):
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or not 1 <= limit <= 5000
        ):
            raise ValueError("Invalid durable outbox flush limit")
        if not self._can_deliver():
            return {
                "delivered": 0,
                "pending": self._pending_count(),
                "transport": self.transport,
            }
        delivered = failed = conflicts = claimed = 0
        items = self._items(limit=limit, now=self._clock())
        for _, version, stored in items:
            if self._stop.is_set():
                break
            now = self._clock()
            if (
                stored["status"] not in ("PENDING", "IN_FLIGHT")
                or stored.get("nextAttemptAt", 0) > now
                or stored.get("leaseUntil", 0) > now
            ):
                continue
            if claimed >= limit:
                break
            record = deepcopy(stored)
            try:
                if record["attempts"] >= self._max_attempts:
                    self._dead_letter(record, version)
                    continue
                record.update(
                    status="IN_FLIGHT",
                    attempts=record["attempts"] + 1,
                    leaseUntil=now + self._lease_seconds,
                    leaseToken=str(uuid4()),
                )
                version = self._save(record, version)
            except StateConflict:
                conflicts += 1
                continue
            claimed += 1
            try:
                outcome = self._deliver(record)
                if outcome is not None:
                    record["result"] = outcome
                record.update(
                    status="DELIVERED", leaseUntil=0, deliveredAt=self._clock()
                )
                self._save(record, version)
                delivered += 1
            except Exception:
                failed += 1
                record.pop("deliveredAt", None)
                record.pop("result", None)
                record.update(
                    status="PENDING",
                    leaseUntil=0,
                    lastErrorCode="DELIVERY_UNVERIFIED",
                    nextAttemptAt=self._clock()
                    + min(
                        self._retry_max,
                        self._retry_base * 2 ** (record["attempts"] - 1),
                    ),
                )
                try:
                    if record["attempts"] >= self._max_attempts:
                        self._dead_letter(record, version)
                    else:
                        self._save(record, version)
                except StateConflict:
                    conflicts += 1
                self.report_infrastructure_error(
                    f"{self.ERROR_PREFIX}_DELIVERY_UNVERIFIED", record["correlationId"]
                )
        return {
            "delivered": delivered,
            "failed": failed,
            "conflicts": conflicts,
            "pending": self._pending_count(),
            "transport": self.transport,
        }

    def _pending_count(self):
        counts = self.stats()["byStatus"]
        return counts.get("PENDING", 0) + counts.get("IN_FLIGHT", 0)

    def stats(self):
        counts = self._store_factory().outbox_counts(domain=self.DOMAIN)
        if any(
            status not in ("PENDING", "IN_FLIGHT", "DELIVERED", "DEAD_LETTERED")
            or not isinstance(count, int)
            or count < 0
            for status, count in counts.items()
        ):
            raise RuntimeError("Durable outbox status integrity mismatch")
        return {
            "transport": self.transport,
            "persistence": "MSSQL",
            "records": sum(counts.values()),
            "byStatus": counts,
        }

    def start(self):
        if self._worker and self._worker.is_alive():
            return
        self.assert_durable_ready()
        self._stop.clear()
        self._worker = threading.Thread(
            target=self._run,
            name=f"pcf-{self.DOMAIN.lower().replace('_', '-')}",
            daemon=True,
        )
        self._worker.start()

    def _run(self):
        while not self._stop.is_set():
            try:
                self.flush()
            except Exception:
                self.report_infrastructure_error(
                    f"{self.ERROR_PREFIX}_RECOVERY_FAILED", str(uuid4())
                )
            self._stop.wait(5)

    def stop(self):
        self._stop.set()
        if self._worker:
            self._worker.join(timeout=self._send_timeout + 5)


class DurableBalanceObservations:
    DOMAIN = "LEDGER_BALANCE_OBSERVATION"
    PARTITION = (
        "tenant_id",
        "institution_id",
        "account_id",
        "ledger_id",
        "ledger_type",
        "currency",
        "asset",
        "source_system",
        "source_id",
        "channel",
    )

    def __init__(self, store_factory):
        self._store_factory = store_factory

    @classmethod
    def _partition(cls, event):
        return {key: getattr(event, key) for key in cls.PARTITION}

    @staticmethod
    def _event(snapshot, tenant):
        from .ledger_live import AuthorityLevel, LedgerEvent, LedgerEventStore

        event = LedgerEvent(**snapshot)
        LedgerEventStore._validate_financial(event)
        if (
            event.tenant_id != tenant
            or event.booked_balance is None
            or not event.account_id
            or not event.currency
            or not event.ledger_event_id
            or type(event.source_authority_level) is not int
        ):
            raise ValueError("Invalid durable balance observation")
        AuthorityLevel(event.source_authority_level)
        return event

    @classmethod
    def _comparison(cls, previous, current, version):
        from decimal import Decimal

        if previous is None or Decimal(previous.booked_balance) == Decimal(
            current.booked_balance
        ):
            return None
        if cls._partition(previous) != cls._partition(current):
            raise RuntimeError("Balance observation partition integrity mismatch")
        return {
            "tenantId": current.tenant_id,
            "institutionId": current.institution_id,
            "accountId": current.account_id,
            "ledgerId": current.ledger_id,
            "ledgerType": current.ledger_type,
            "currency": current.currency,
            "asset": current.asset,
            "sourceSystem": current.source_system,
            "sourceId": current.source_id,
            "channel": current.channel,
            "previousLedgerEventId": previous.ledger_event_id,
            "currentLedgerEventId": current.ledger_event_id,
            "previousBooked": previous.booked_balance,
            "currentBooked": current.booked_balance,
            "delta": str(
                Decimal(current.booked_balance) - Decimal(previous.booked_balance)
            ),
            "authorityLevel": min(
                previous.source_authority_level, current.source_authority_level
            ),
            "comparisonScope": "DURABLE_OBSERVATION_ORDER",
            "previousObservationVersion": version - 1,
            "currentObservationVersion": version,
        }

    def _receipt(self, receipt, event, tenant):
        from .ledger_live import LedgerEventStore, canonical_json

        version, payload = receipt
        if type(version) is not int or version < 1:
            raise RuntimeError("Balance observation version integrity mismatch")
        original = self._event(payload["event"], tenant)
        LedgerEventStore._duplicate(event, original)
        previous = (
            self._event(payload["previous"], tenant)
            if payload["previous"] is not None
            else None
        )
        if (version == 1) != (previous is None) or (
            previous is not None
            and previous.ledger_event_id == original.ledger_event_id
        ):
            raise RuntimeError("Balance predecessor integrity mismatch")
        expected = self._comparison(previous, original, version)
        if (
            self._partition(event) != self._partition(original)
            or (
                previous is not None
                and self._partition(previous) != self._partition(original)
            )
            or canonical_json(expected) != canonical_json(payload["comparison"])
        ):
            raise RuntimeError("Balance comparison integrity mismatch")
        return deepcopy(expected)

    def observe(self, event):
        from .ledger_live import canonical_json

        if event.booked_balance is None or not event.account_id or not event.currency:
            return None
        store = self._store_factory()
        self._event(asdict(event), store.tenant_id)
        identity = ledger_message_id(
            "ledger.balance.observation", canonical_json(self._partition(event))
        )
        for _ in range(5):
            prior = store.load_operation(self.DOMAIN, event.ledger_event_id, identity)
            if prior is not None:
                return self._receipt(prior, event, store.tenant_id)
            cursor = store.load(self.DOMAIN, identity)
            version = cursor[0] if cursor else 0
            previous = (
                self._event(cursor[1]["event"], store.tenant_id) if cursor else None
            )
            if previous is not None:
                if self._partition(previous) != self._partition(event):
                    raise RuntimeError(
                        "Balance observation partition integrity mismatch"
                    )
                if previous.ledger_event_id == event.ledger_event_id:
                    committed = store.load_operation(
                        self.DOMAIN, event.ledger_event_id, identity
                    )
                    if committed is not None:
                        return self._receipt(committed, event, store.tenant_id)
                    raise RuntimeError(
                        "Balance observation operation history is unavailable"
                    )
            payload = {
                "event": asdict(event),
                "previous": asdict(previous) if previous else None,
                "comparison": self._comparison(previous, event, version + 1),
            }
            try:
                store.save(
                    self.DOMAIN,
                    identity,
                    payload,
                    expected_version=version,
                    operation_id=event.ledger_event_id,
                    correlation_id=event.correlation_id
                    or event.uetr
                    or event.ledger_event_id,
                )
            except StateConflict:
                continue
            committed = store.load_operation(
                self.DOMAIN, event.ledger_event_id, identity
            )
            if committed is None:
                raise RuntimeError("Balance observation commit is unverified")
            return self._receipt(committed, event, store.tenant_id)
        raise RuntimeError("Balance observation contention requires retry")


class DurableLedgerInbox(DurableLedgerOutbox):
    DOMAIN = "LEDGER_INBOX"
    ERROR_PREFIX = "PCF_INBOX"

    def __init__(
        self, store_factory, processor, *, completion_processor=None, **options
    ):
        if not callable(processor) or (
            completion_processor is not None and not callable(completion_processor)
        ):
            raise ValueError("A ledger evidence processor is required")
        super().__init__(store_factory, **options)
        self._processor = processor
        self._completion_processor = completion_processor

    @property
    def tenant_id(self):
        return self._store_factory().tenant_id

    def _validate_work(self, work):
        if work is None:
            return
        if (
            not isinstance(work, dict)
            or work.get("kind") != "RECONCILIATION"
            or work.get("tenantId") != self.tenant_id
            or not isinstance(work.get("run"), dict)
            or not work["run"].get("runId")
            or not isinstance(work.get("notifications"), list)
            or not isinstance(work.get("discrepancies"), list)
            or self._completion_processor is None
        ):
            raise ValueError("Invalid reconciliation recovery manifest")
        for notification in work["notifications"]:
            if (
                notification.get("eventName") not in LEDGER_LIVE_EVENTS
                or not isinstance(notification.get("body"), dict)
                or not notification.get("idempotencyKey")
            ):
                raise ValueError("Invalid reconciliation notification manifest")

    @property
    def transport(self):
        return "LOCAL_EVIDENCE_PROCESSOR"

    def _can_deliver(self):
        return True

    def _restore(self, snapshots, *, allow_empty=False):
        from .ledger_live import (
            AuthorityLevel,
            EvidenceType,
            LedgerEvent,
            LedgerEventStore,
            LedgerEventType,
        )

        if (
            not isinstance(snapshots, list)
            or not (0 if allow_empty else 1) <= len(snapshots) <= 5000
        ):
            raise ValueError("Invalid ledger evidence batch")
        tenant = self._store_factory().tenant_id
        events = [LedgerEvent(**snapshot) for snapshot in snapshots]
        seen = {}
        for event in events:
            LedgerEventStore._validate_financial(event)
            if event.ledger_event_id in seen:
                LedgerEventStore._duplicate(event, seen[event.ledger_event_id])
            seen[event.ledger_event_id] = event
            if event.tenant_id != tenant:
                raise ValueError("Evidence tenant differs from the configured inbox")
            if (
                type(event.source_authority_level) is not int
                or type(event.claimed_authority_level) is not int
            ):
                raise ValueError("Invalid journaled evidence authority")
            AuthorityLevel(event.source_authority_level)
            AuthorityLevel(event.claimed_authority_level)
            EvidenceType(event.evidence_type)
            LedgerEventType(event.event_type)
            if not event.ledger_event_id or not event.payload_hash:
                raise ValueError("Journaled evidence identity is required")
        return events

    def _validate_existing(self, events, record, work=None):
        from .ledger_live import LedgerEventStore, canonical_json

        if canonical_json(record["body"].get("work")) != canonical_json(work):
            raise StateConflict("Reconciliation recovery manifest conflict")
        original = self._restore(record["body"]["events"], allow_empty=work is not None)
        by_id = {event.ledger_event_id: event for event in original}
        if set(by_id) != {event.ledger_event_id for event in events}:
            raise StateConflict("Evidence inbox identity conflict")
        for event in events:
            LedgerEventStore._duplicate(event, by_id[event.ledger_event_id])

    def stage(self, events, *, work=None):
        self._validate_work(work)
        snapshots = [asdict(event) for event in events]
        self._restore(snapshots, allow_empty=work is not None)
        ids = sorted(event.ledger_event_id for event in events)
        key = json.dumps(
            ids if work is None else {"events": ids, "runId": work["run"]["runId"]},
            separators=(",", ":"),
        )
        identity = ledger_message_id("ledger.entry.detected", key)
        store = self._store_factory()
        existing = store.load(self.DOMAIN, identity)
        if existing:
            self._validate_existing(events, existing[1], work)
            return identity, True
        self.enqueue(
            "ledger.entry.detected",
            {
                "events": snapshots,
                **({"work": deepcopy(work)} if work is not None else {}),
            },
            idempotency_key=key,
            correlation_id=(
                work["run"]["runId"]
                if work is not None
                else events[0].correlation_id or events[0].uetr or identity
            ),
        )
        stored = store.load(self.DOMAIN, identity)
        if stored is None:
            raise RuntimeError("Evidence inbox persistence is unverified")
        self._validate_existing(events, stored[1], work)
        return identity, False

    def _deliver(self, record):
        work = record["body"].get("work")
        self._validate_work(work)
        result = self._processor(
            self._restore(record["body"]["events"], allow_empty=work is not None)
        )
        if not isinstance(result, dict):
            raise RuntimeError("Ledger evidence processor did not return a result")
        if work is not None:
            result = self._completion_processor(work, result)
            if not isinstance(result, dict):
                raise RuntimeError("Reconciliation completion did not return a result")
        return result

    def accept(self, events, *, work=None):
        identity, duplicate = self.stage(events, work=work)
        record = self._store_factory().load(self.DOMAIN, identity)[1]
        if record["status"] != "DELIVERED":
            self.flush(limit=1)
            record = self._store_factory().load(self.DOMAIN, identity)[1]
        if record["status"] == "DELIVERED":
            result = deepcopy(record["result"])
            if duplicate:
                if work is None:
                    for item in result.get("results", []):
                        item.update(accepted=False, duplicate=True)
                else:
                    result["discrepanciesRaised"] = []
            return True, result
        return False, {
            "status": (
                "PROCESSING_PENDING"
                if record["status"] != "DEAD_LETTERED"
                else "REVIEW_REQUIRED"
            ),
            "inboxId": identity,
            "correlationId": record["correlationId"],
            "eventType": "pcf.evidence.ingest.pending",
            "causationId": identity,
            "timestampUtc": record["body"]["timestampUtc"],
        }

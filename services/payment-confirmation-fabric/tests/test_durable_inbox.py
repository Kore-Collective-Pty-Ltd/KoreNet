from copy import deepcopy

import pytest
from pcf import ledger_live as ll
from pcf.durable_outbox import (
    DurableBalanceObservations,
    DurableLedgerInbox,
    DurableLedgerOutbox,
)
from test_durable_outbox import Store
from test_durable_outbox import setup as outbox_setup
from test_ledger_live import client, ev


@pytest.fixture
def pipeline(client, outbox_setup, monkeypatch):
    _, api, _ = client
    journal, now, errors, _ = outbox_setup
    persisted, writes = {}, []

    def writer(event):
        if event.ledger_event_id in persisted:
            return False
        persisted[event.ledger_event_id] = deepcopy(event)
        writes.append(event.ledger_event_id)
        return True

    def reader(**keys):
        return [
            deepcopy(event)
            for event in persisted.values()
            if all(
                getattr(event, key) == value
                for key, value in keys.items()
                if value is not None
            )
        ]

    def restart(processor=None):
        store = Store(journal.rows, history=journal.history)
        outbox = DurableLedgerOutbox(lambda: store, clock=lambda: now[0])
        inbox = DurableLedgerInbox(
            lambda: store,
            processor or api._process_ingest,
            clock=lambda: now[0],
            completion_processor=api._complete_reconciliation,
        )
        for queue in (inbox, outbox):
            queue.report_infrastructure_error = lambda *args: errors.append(args)
        monkeypatch.setattr(api, "OUTBOX", outbox)
        monkeypatch.setattr(
            api, "BALANCE_OBSERVATIONS", DurableBalanceObservations(lambda: store)
        )
        monkeypatch.setattr(api, "INBOX", inbox)
        monkeypatch.setattr(
            api, "STORE", ll.LedgerEventStore(writer=writer, reader=reader)
        )
        monkeypatch.setattr(api, "_DECISIONS", {})
        return inbox, outbox, store

    event = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        tenant_id=journal.tenant_id,
        amount="5.0000",
        currency="USD",
        correlation_id="synthetic-intake",
    )
    inbox, outbox, store = restart()
    return api, event, now, writes, restart, inbox, outbox, store


def test_journal_failure_prevents_evidence_insert(pipeline):
    from fastapi import HTTPException

    api, event, _, writes, _, _, _, store = pipeline
    store.fail = True
    with pytest.raises(HTTPException) as failure:
        api._ingest([event])
    assert failure.value.status_code == 503
    assert writes == []
    assert store.rows == {}


def test_crash_after_journal_is_recovered_without_provider_redelivery(pipeline):
    api, event, _, writes, restart, inbox, _, _ = pipeline
    identity, _ = inbox.stage([event])
    assert writes == []
    restored, outbox, store = restart()
    assert restored.flush()["delivered"] == 1
    assert writes == [event.ledger_event_id]
    assert store.load("LEDGER_INBOX", identity)[1]["status"] == "DELIVERED"
    assert "ledger.entry.detected" in {
        record["eventName"] for record in outbox.pending()
    }


@pytest.mark.parametrize("boundary", ["after_evidence", "before_inbox_ack"])
def test_crash_windows_recover_canonical_evidence_without_second_insert(
    pipeline, monkeypatch, boundary
):
    api, event, now, writes, restart, inbox, outbox, store = pipeline

    def crash(*args, **kwargs):
        raise SystemExit("synthetic process crash")

    if boundary == "after_evidence":
        monkeypatch.setattr(outbox, "enqueue", crash)
    else:
        save = store.save

        def fail_ack(domain, identity, payload, **options):
            if domain == "LEDGER_INBOX" and payload["status"] == "DELIVERED":
                crash()
            return save(domain, identity, payload, **options)

        monkeypatch.setattr(store, "save", fail_ack)
    with pytest.raises(SystemExit, match="synthetic process crash"):
        api._ingest([event])
    assert writes == [event.ledger_event_id]
    now[0] += 61
    restored, output, _ = restart()
    assert restored.flush()["delivered"] == 1
    assert writes == [event.ledger_event_id]
    records = output.pending()
    assert (
        sum(record["eventName"] == "ledger.entry.detected" for record in records) == 1
    )
    assert (
        sum(record["eventName"] == "ledger.transaction.posted" for record in records)
        == 1
    )
    detected = next(
        record for record in records if record["eventName"] == "ledger.entry.detected"
    )
    assert detected["body"]["event"] == event.to_dict()


def test_conflicting_duplicates_inside_one_batch_do_not_create_journal_or_evidence(
    pipeline,
):
    _, event, _, writes, _, inbox, _, store = pipeline
    changed = deepcopy(event)
    changed.amount = "6.0000"
    with pytest.raises(RuntimeError, match="conflicting"):
        inbox.stage([event, changed])
    assert writes == [] and not store.rows


def test_unauthenticated_http_request_cannot_stage_inbox(pipeline, client):
    _, event, _, writes, _, _, _, store = pipeline
    http, _, _ = client
    response = http.post(
        "/ledger/events",
        json={"kind": "balance", "tenant_id": event.tenant_id, "payload": {}},
    )
    assert response.status_code in (401, 503)
    assert writes == [] and not store.rows


@pytest.mark.parametrize("complete", [True, False])
def test_authenticated_http_ingress_uses_durable_inbox(
    pipeline, client, monkeypatch, complete
):
    api, event, _, writes, restart, inbox, _, _ = pipeline
    http, _, app = client
    normalized = []
    monkeypatch.setitem(
        app.app.dependency_overrides,
        api._principal_dep,
        lambda: "synthetic-verified-source",
    )

    def build(body, principal):
        normalized.append(principal)
        return [event]

    monkeypatch.setattr(api, "_build", build)
    if not complete:

        def unavailable(events):
            raise RuntimeError("synthetic processing outage")

        inbox, _, _ = restart(unavailable)
    response = http.post("/ledger/events", json={"kind": "synthetic-unit-payload"})
    assert normalized == ["synthetic-verified-source"]
    assert response.status_code == (200 if complete else 202)
    assert inbox.stats()["byStatus"] == {"DELIVERED" if complete else "PENDING": 1}
    assert writes == ([event.ledger_event_id] if complete else [])


def test_discrepancy_notification_recovers_after_record_commit(pipeline, monkeypatch):
    from pcf import truth_mesh as tm

    api, _, _, _, _, _, outbox, _ = pipeline
    monkeypatch.setattr(api, "DISCREPANCIES", tm.DiscrepancyRegister())
    discrepancy = tm.Discrepancy(
        "synthetic-discrepancy",
        tm.DiscrepancyKind.CONTRADICTION,
        tm.Severity.HIGH,
        "synthetic-subject",
        "synthetic-source",
        ("synthetic-ref",),
    )
    enqueue = outbox.enqueue

    def reject(*args, **kwargs):
        raise RuntimeError("synthetic enqueue outage")

    monkeypatch.setattr(outbox, "enqueue", reject)
    with pytest.raises(RuntimeError, match="enqueue outage"):
        api._escalate([discrepancy], "synthetic-correlation")
    monkeypatch.setattr(outbox, "enqueue", enqueue)
    assert api._escalate([discrepancy], "synthetic-correlation") == []
    assert (
        sum(record["eventName"] == tm.ESCALATION_EVENT for record in outbox.pending())
        == 1
    )


def test_completed_duplicate_returns_duplicate_without_reprocessing(pipeline):
    api, event, _, writes, _, _, _, _ = pipeline
    first = api._ingest([event])
    assert first["results"][0]["accepted"] is True
    second = api._ingest([event])
    assert second["results"][0]["duplicate"] is True
    assert second["results"][0]["accepted"] is False
    assert writes == [event.ledger_event_id]


@pytest.mark.parametrize(
    "field,value",
    [("amount", "6.0000"), ("currency", "EUR"), ("source_authority_level", 0)],
)
def test_changed_duplicate_cannot_replace_journaled_economics_or_authority(
    pipeline, field, value
):
    _, event, _, writes, _, inbox, _, _ = pipeline
    inbox.stage([event])
    changed = deepcopy(event)
    setattr(changed, field, value)
    with pytest.raises(RuntimeError, match="conflicting"):
        inbox.stage([changed])
    assert writes == []


def test_inbox_rejects_cross_tenant_before_evidence_or_queue_write(pipeline):
    _, event, _, writes, _, inbox, _, store = pipeline
    event.tenant_id = "other-synthetic-tenant"
    with pytest.raises(ValueError, match="tenant"):
        inbox.stage([event])
    assert writes == [] and not store.rows


def test_pending_processing_is_202_not_completed_and_retries_are_durable(pipeline):
    api, event, now, writes, restart, _, _, _ = pipeline

    def failed_processor(events):
        raise RuntimeError("synthetic private dependency details")

    _, _, store = restart(failed_processor)
    response = api._ingest([event])
    assert response.status_code == 202
    assert b"PROCESSING_PENDING" in response.body
    assert b"private dependency" not in response.body
    assert writes == []
    assert "private dependency" not in str(store.rows)
    now[0] += 2
    restored, _, _ = restart()
    assert restored.flush()["delivered"] == 1
    assert writes == [event.ledger_event_id]


@pytest.mark.parametrize("operation", ["assert_durable_ready", "start"])
def test_inbox_startup_failure_stops_pipeline_before_watch(
    client, monkeypatch, operation
):
    _, api, app = client
    started, stopped, errors = [], [], []
    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: True, reader=lambda **keys: []),
    )
    monkeypatch.setattr(app.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(app, "_verify_sql_evidence_store", lambda: None)
    monkeypatch.setattr(app.watch, "start", lambda: started.append(True))
    monkeypatch.setattr(api.OUTBOX, "stop", lambda: stopped.append("outbox"))
    monkeypatch.setattr(api.INBOX, "stop", lambda: stopped.append("inbox"))
    monkeypatch.setattr(
        api.OUTBOX, "report_infrastructure_error", lambda *args: errors.append(args)
    )

    def unavailable():
        raise RuntimeError("synthetic private inbox connection")

    monkeypatch.setattr(api.INBOX, operation, unavailable)
    with pytest.raises(RuntimeError, match="verified durable inbox") as failure:
        app._start_watch()
    assert "private inbox connection" not in str(failure.value)
    assert not started and stopped == ["inbox", "outbox"]
    assert errors[0][0] == "PCF_INBOX_STORAGE_UNAVAILABLE"


def test_worker_processes_evidence_with_broker_transport_disabled(pipeline):
    from threading import Event

    api, event, _, writes, restart, _, _, _ = pipeline
    finished = Event()

    def process(events):
        result = api._process_ingest(events)
        finished.set()
        return result

    inbox, _, _ = restart(process)
    inbox.stage([event])
    inbox.start()
    try:
        assert finished.wait(timeout=2)
    finally:
        inbox.stop()
    assert not inbox._worker.is_alive()
    assert writes == [event.ledger_event_id]
    assert inbox.stats()["byStatus"] == {"DELIVERED": 1}


@pytest.mark.parametrize(
    "field,value",
    [
        ("tenant_id", "other-tenant"),
        ("currency", "EUR"),
        ("asset", "other-asset"),
        ("ledger_id", "other-ledger"),
        ("source_id", "other-source"),
        ("source_system", "other-system"),
    ],
)
def test_balance_observations_are_partitioned_by_tenant_economics_and_source(
    pipeline, field, value
):
    _, first, _, _, _, _, _, _ = pipeline
    first.account_id, first.booked_balance = "synthetic-account", "100"
    second = deepcopy(first)
    second.ledger_event_id = "synthetic-next-balance"
    second.booked_balance = "110"
    setattr(second, field, value)
    store = ll.LedgerEventStore()
    assert store.ingest(first).balance_delta is None
    assert store.ingest(second).balance_delta is None


def test_balance_comparison_does_not_upgrade_the_weaker_observation(pipeline):
    _, first, _, _, _, _, _, _ = pipeline
    first.account_id, first.booked_balance, first.source_authority_level = (
        "synthetic-account",
        "100",
        0,
    )
    second = deepcopy(first)
    second.ledger_event_id, second.booked_balance, second.source_authority_level = (
        "synthetic-next-balance",
        "110",
        6,
    )
    store = ll.LedgerEventStore()
    store.ingest(first)
    delta = store.ingest(second).balance_delta
    assert delta["authorityLevel"] == 0
    assert delta["previousLedgerEventId"] == first.ledger_event_id
    assert delta["currentLedgerEventId"] == second.ledger_event_id
    assert delta["comparisonScope"] == "PROCESS_OBSERVATIONS"


def test_numerically_equal_balance_observations_do_not_emit_zero_changes(pipeline):
    _, first, _, _, _, _, _, _ = pipeline
    first.account_id, first.booked_balance = "synthetic-account", "100"
    second = deepcopy(first)
    second.ledger_event_id, second.booked_balance = "synthetic-next-balance", "100.0000"
    store = ll.LedgerEventStore()
    store.ingest(first)
    assert store.ingest(second).balance_delta is None


@pytest.mark.parametrize("value", ["NaN", "Infinity", "not-a-number"])
def test_invalid_financial_observations_fail_before_evidence_write(pipeline, value):
    _, event, _, _, _, _, _, _ = pipeline
    writes = []
    event.booked_balance = value
    store = ll.LedgerEventStore(writer=lambda evidence: writes.append(evidence) or True)
    with pytest.raises(ValueError, match="financial"):
        store.ingest(event)
    assert writes == [] and len(store) == 0


def balance_observation(event, identity, booked):
    result = deepcopy(event)
    result.ledger_event_id = identity
    result.account_id = "synthetic-balance-account"
    result.booked_balance = booked
    result.payload_hash = ll.sha256(
        ll.canonical_json({"syntheticId": identity, "booked": booked})
    )
    return result


def test_durable_balance_predecessor_survives_service_recreation(pipeline):
    api, event, _, writes, restart, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    second = balance_observation(event, "synthetic-balance-2", "75")
    api._ingest([first])
    _, output, _ = restart()
    api._ingest([second])
    changes = [
        row["body"]
        for row in output.pending()
        if row["eventName"] == "ledger.balance.changed"
    ]
    assert len(changes) == 1
    assert changes[0]["delta"] == "-25"
    assert changes[0]["previousLedgerEventId"] == first.ledger_event_id
    assert changes[0]["comparisonScope"] == "DURABLE_OBSERVATION_ORDER"
    assert changes[0]["currentObservationVersion"] == 2
    assert len(writes) == 2
    assert store.record_items(DurableBalanceObservations.DOMAIN)[0][1] == 2


def test_balance_crash_recovery_uses_original_comparison_after_later_observations(
    pipeline, monkeypatch
):
    api, event, now, writes, restart, _, _, _ = pipeline
    first, second, third = [
        balance_observation(event, f"synthetic-balance-{i}", value)
        for i, value in enumerate(("100", "80", "90"), 1)
    ]
    api._ingest([first])
    observe = api.BALANCE_OBSERVATIONS.observe

    def interrupted(evidence):
        result = observe(evidence)
        if evidence.ledger_event_id == second.ledger_event_id:
            raise SystemExit("synthetic balance commit interruption")
        return result

    monkeypatch.setattr(api.BALANCE_OBSERVATIONS, "observe", interrupted)
    with pytest.raises(SystemExit, match="balance commit interruption"):
        api._ingest([second])
    api._ingest([third])
    now[0] += 61
    inbox, output, store = restart()
    assert inbox.flush()["delivered"] == 1
    changes = {
        row["body"]["currentLedgerEventId"]: row["body"]
        for row in output.pending()
        if row["eventName"] == "ledger.balance.changed"
    }
    assert changes[second.ledger_event_id]["delta"] == "-20"
    assert (
        changes[second.ledger_event_id]["previousLedgerEventId"]
        == first.ledger_event_id
    )
    assert changes[third.ledger_event_id]["delta"] == "10"
    assert (
        changes[third.ledger_event_id]["previousLedgerEventId"]
        == second.ledger_event_id
    )
    cursor = store.record_items(DurableBalanceObservations.DOMAIN)[0]
    assert (
        cursor[1] == 3
        and cursor[2]["event"]["ledger_event_id"] == third.ledger_event_id
    )
    assert len(writes) == 3


def test_ambiguous_balance_commit_recovers_without_cursor_readvance(
    pipeline, monkeypatch
):
    api, event, now, writes, restart, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    second = balance_observation(event, "synthetic-balance-2", "80")
    api._ingest([first])
    save = store.save

    def ambiguous(domain, *args, **kwargs):
        result = save(domain, *args, **kwargs)
        if domain == DurableBalanceObservations.DOMAIN:
            raise RuntimeError("synthetic commit acknowledgement missing")
        return result

    monkeypatch.setattr(store, "save", ambiguous)
    assert api._ingest([second]).status_code == 202
    now[0] += 61
    inbox, output, recovered = restart()
    assert inbox.flush()["delivered"] == 1
    assert recovered.record_items(DurableBalanceObservations.DOMAIN)[0][1] == 2
    changes = [
        row["body"]
        for row in output.pending()
        if row["eventName"] == "ledger.balance.changed"
    ]
    assert len(changes) == 1 and changes[0]["delta"] == "-20"
    assert len(writes) == 2


def test_balance_compare_and_swap_contention_reloads_committed_predecessor(
    pipeline, monkeypatch
):
    api, event, _, _, _, _, _, store = pipeline
    first, second, competing = [
        balance_observation(event, f"synthetic-balance-{i}", value)
        for i, value in enumerate(("100", "80", "90"), 1)
    ]
    observer = api.BALANCE_OBSERVATIONS
    observer.observe(first)
    save, conflicted = store.save, []

    def racing(domain, *args, **kwargs):
        if domain == observer.DOMAIN and not conflicted:
            conflicted.append(True)
            observer.observe(competing)
        return save(domain, *args, **kwargs)

    monkeypatch.setattr(store, "save", racing)
    result = observer.observe(second)
    assert result["delta"] == "-10" and result["currentObservationVersion"] == 3
    assert result["previousLedgerEventId"] == competing.ledger_event_id
    assert observer.observe(second) == result


@pytest.mark.parametrize(
    "field,value",
    [
        ("currency", "EUR"),
        ("asset", "other-asset"),
        ("ledger_id", "other-ledger"),
        ("source_id", "other-source"),
        ("source_system", "other-system"),
        ("channel", "other-channel"),
    ],
)
def test_durable_balance_partition_isolation(pipeline, field, value):
    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    second = balance_observation(event, "synthetic-balance-2", "80")
    setattr(second, field, value)
    assert api.BALANCE_OBSERVATIONS.observe(first) is None
    assert api.BALANCE_OBSERVATIONS.observe(second) is None
    assert len(store.record_items(DurableBalanceObservations.DOMAIN)) == 2


@pytest.mark.parametrize("same_event", [False, True])
def test_concurrent_balance_observations_preserve_one_versioned_order(
    pipeline, monkeypatch, same_event
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock

    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    second = (
        first if same_event else balance_observation(event, "synthetic-balance-2", "90")
    )
    load, barrier, lock, reads = store.load, Barrier(2), Lock(), []

    def synchronized_read(domain, identity):
        result = load(domain, identity)
        with lock:
            wait = domain == DurableBalanceObservations.DOMAIN and len(reads) < 2
            if wait:
                reads.append(True)
        if wait:
            barrier.wait(timeout=5)
        return result

    monkeypatch.setattr(store, "load", synchronized_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(api.BALANCE_OBSERVATIONS.observe, evidence)
            for evidence in (first, second)
        ]
        results = [future.result(timeout=10) for future in futures]
    cursor = store.record_items(DurableBalanceObservations.DOMAIN)[0]
    assert cursor[1] == (1 if same_event else 2)
    if same_event:
        assert results == [None, None]
    else:
        changes = [result for result in results if result is not None]
        assert len(changes) == 1 and changes[0]["currentObservationVersion"] == 2
        assert {
            changes[0]["previousLedgerEventId"],
            changes[0]["currentLedgerEventId"],
        } == {first.ledger_event_id, second.ledger_event_id}


def test_projection_revision_after_process_cache_loss_versions_material_evidence(
    pipeline,
):
    api, event, _, _, _, _, outbox, _ = pipeline
    first = balance_observation(event, "synthetic-projection-1", "100")
    second = balance_observation(event, "synthetic-projection-2", "90")
    assert isinstance(api._ingest([first]), dict)
    api._DECISIONS.clear()
    assert isinstance(api._ingest([second]), dict)
    revisions = [
        row for row in outbox.pending() if row["eventName"] == "payment.posted"
    ]
    evidence_counts = sorted(
        len(row["body"]["decision"]["EvidenceSet"]) for row in revisions
    )
    assert len(revisions) == 2
    assert len({row["messageId"] for row in revisions}) == 2
    assert len({row["body"]["projectionRevision"] for row in revisions}) == 2
    assert evidence_counts == [1, 2]


def test_durable_balance_rejects_conflicting_replay_or_foreign_tenant(pipeline):
    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    api.BALANCE_OBSERVATIONS.observe(first)
    changed = deepcopy(first)
    changed.booked_balance = "101"
    with pytest.raises(RuntimeError, match="conflicting financial"):
        api.BALANCE_OBSERVATIONS.observe(changed)
    changed.tenant_id = "other-tenant"
    with pytest.raises(ValueError, match="balance observation"):
        api.BALANCE_OBSERVATIONS.observe(changed)
    assert store.record_items(DurableBalanceObservations.DOMAIN)[0][1] == 1


def test_balance_duplicate_commit_between_operation_and_cursor_reads_is_recovered(
    pipeline, monkeypatch
):
    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    api.BALANCE_OBSERVATIONS.observe(first)
    load, missed = store.load_operation, []

    def initially_uncommitted(*args):
        if not missed:
            missed.append(True)
            return None
        return load(*args)

    monkeypatch.setattr(store, "load_operation", initially_uncommitted)
    assert api.BALANCE_OBSERVATIONS.observe(first) is None
    assert store.record_items(DurableBalanceObservations.DOMAIN)[0][1] == 1


def test_missing_balance_operation_history_is_not_recomputed(pipeline):
    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    api.BALANCE_OBSERVATIONS.observe(first)
    store.history.pop(
        (store.tenant_id, DurableBalanceObservations.DOMAIN, first.ledger_event_id)
    )
    with pytest.raises(RuntimeError, match="history is unavailable"):
        api.BALANCE_OBSERVATIONS.observe(first)


def test_balance_receipt_integrity_is_checked_before_replay(pipeline):
    api, event, _, _, _, _, _, store = pipeline
    first = balance_observation(event, "synthetic-balance-1", "100")
    api.BALANCE_OBSERVATIONS.observe(first)
    key = (store.tenant_id, DurableBalanceObservations.DOMAIN, first.ledger_event_id)
    store.history[key][2]["comparison"] = {"delta": "invented"}
    with pytest.raises(RuntimeError, match="comparison integrity"):
        api.BALANCE_OBSERVATIONS.observe(first)


def reconciliation_request():
    return {
        "expected": [
            {
                "itemId": "expected-1",
                "amount": "5",
                "currency": "USD",
                "payment_id": "synthetic-payment",
            }
        ],
        "actual": [
            {
                "itemId": "actual-1",
                "amount": "5",
                "currency": "USD",
                "payment_id": "synthetic-payment",
                "authorityLevel": 9,
            }
        ],
    }


@pytest.mark.parametrize("boundary", [0, 1, 2])
def test_reconciliation_manifest_recovers_complete_run_without_caller_retry(
    pipeline, monkeypatch, boundary
):
    api, _, now, writes, restart, _, outbox, store = pipeline
    enqueue = outbox.enqueue
    calls = []

    def fail_at_boundary(*args, **kwargs):
        if boundary == 0:
            raise SystemExit("synthetic run interruption")
        result = enqueue(*args, **kwargs)
        calls.append(args[0])
        if len(calls) == boundary:
            raise SystemExit("synthetic run interruption")
        return result

    monkeypatch.setattr(outbox, "enqueue", fail_at_boundary)
    with pytest.raises(SystemExit, match="run interruption"):
        api.reconcile(reconciliation_request())
    assert writes == []
    assert len(store.record_items("LEDGER_INBOX")) == 1
    now[0] += 61
    restored, output, _ = restart()
    assert restored.flush()["delivered"] == 1
    names = [item["eventName"] for item in output.pending()]
    assert names.count("ledger.reconciliation.completed") == 1
    assert names.count("ledger.payment.matched") == 1
    before = deepcopy(names)
    completed = api.reconcile(reconciliation_request())
    assert completed["reconciledFinalEventsMinted"] == 0
    assert completed["status"] == "COMPLETED"
    assert [item["eventName"] for item in output.pending()] == before


def test_unverified_reconciliation_completion_stays_pending(pipeline, monkeypatch):
    api, _, _, _, _, inbox, _, _ = pipeline
    monkeypatch.setattr(inbox, "_completion_processor", lambda *args: None)
    response = api.reconcile(reconciliation_request())
    assert response.status_code == 202
    assert inbox.stats()["byStatus"] == {"PENDING": 1}


def test_reconciliation_journal_failure_prevents_partial_notifications(pipeline):
    from fastapi import HTTPException

    api, _, _, writes, _, _, outbox, store = pipeline
    store.fail = True
    with pytest.raises(HTTPException) as failure:
        api.reconcile(reconciliation_request())
    assert failure.value.status_code == 503
    assert not store.rows and not writes
    assert outbox.pending() == []


def test_reconciliation_requires_authenticated_http_caller(pipeline, client):
    _, _, _, writes, _, _, _, store = pipeline
    http, _, _ = client
    response = http.post("/ledger/reconcile", json=reconciliation_request())
    assert response.status_code in (401, 503)
    assert not writes and not store.rows


def test_reconciliation_rejects_missing_or_cross_tenant_canonical_evidence(
    pipeline, monkeypatch
):
    from fastapi import HTTPException

    api, event, _, _, _, _, _, store = pipeline
    request = reconciliation_request()
    request["actualLedgerEventIds"] = ["synthetic-missing-id"]
    with pytest.raises(HTTPException) as missing:
        api.reconcile(request)
    assert missing.value.status_code == 409
    event.tenant_id = "other-synthetic-tenant"
    monkeypatch.setattr(api.STORE, "get", lambda identity: event)
    with pytest.raises(HTTPException) as foreign:
        api.reconcile(request)
    assert foreign.value.status_code == 409
    assert not store.rows


def test_reconciliation_uses_canonical_bank_evidence_and_configured_tenant(pipeline):
    api, event, _, writes, _, _, _, _ = pipeline
    api._ingest([event])
    result = api.reconcile(
        {
            "expected": [
                {
                    "itemId": "synthetic-expected",
                    "amount": event.amount,
                    "currency": event.currency,
                    "keys": event.keys(),
                }
            ],
            "actualLedgerEventIds": [event.ledger_event_id],
        },
        principal="synthetic-verified-source",
    )
    assert result["reconciledFinalEventsMinted"] == 1
    assert len(writes) == 2
    derived = api.STORE.get(writes[-1])
    assert derived.tenant_id == event.tenant_id
    assert derived.evidence_type == ll.EvidenceType.RECONCILIATION_RESULT.value


def test_manual_reconciliation_actor_is_authenticated_identity_not_payload(pipeline):
    api, _, _, _, _, _, _, _ = pipeline
    request = reconciliation_request()
    request["manualMatches"] = [
        {
            "expectedIds": ["expected-1"],
            "actualIds": ["actual-1"],
            "actor": "payload-claimed-approver",
            "reason": "synthetic review",
        }
    ]
    result = api.reconcile(request, principal="synthetic-verified-source")
    assert result["results"][0]["actor"] == "synthetic-verified-source"


def test_reconciliation_rejects_changed_frozen_manifest(pipeline):
    from pcf.state_mssql import StateConflict

    api, _, _, _, _, inbox, _, store = pipeline
    api.reconcile(reconciliation_request())
    record = store.record_items("LEDGER_INBOX")[0][2]
    work = deepcopy(record["body"]["work"])
    work["notifications"][0]["body"]["status"] = "different-run"
    with pytest.raises(StateConflict, match="manifest conflict"):
        inbox.accept([], work=work)


@pytest.mark.parametrize(
    "field,value",
    [
        ("direction", "C"),
        ("value_date", "2026-12-25"),
        ("authority_level", 6),
        ("reference", "different-reference"),
        ("account", "different-account"),
        ("counterparty", "different-counterparty"),
        ("ledger_event_id", "different-evidence"),
        ("aggregates", ["synthetic-part"]),
    ],
)
def test_reconciliation_identity_includes_semantic_fields(field, value):
    from dataclasses import replace

    from pcf import ledger_recon as lr

    item = lr.ReconItem.from_mapping(reconciliation_request()["actual"][0])
    engine = lr.ReconciliationEngine()
    before = engine.run([], [item]).run_id
    assert engine.run([], [replace(item, **{field: value})]).run_id != before


def test_reconciliation_identity_includes_policy_and_rejects_duplicate_ids():
    from pcf import ledger_recon as lr

    item = lr.ReconItem.from_mapping(reconciliation_request()["actual"][0])
    before = lr.ReconciliationEngine().run([], [item]).run_id
    assert (
        lr.ReconciliationEngine(lr.ReconPolicy(timing_window_days=4))
        .run([], [item])
        .run_id
        != before
    )
    with pytest.raises(ValueError, match="Duplicate reconciliation"):
        lr.ReconciliationEngine().run([], [item, item])

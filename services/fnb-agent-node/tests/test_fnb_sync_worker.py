"""Tests for the FNB ledger-sync / reconciliation worker.

Inline module purge — sibling services under services/ share top-level module
names and pytest's prepend import mode lets the first suite to import win.
"""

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

import pytest  # noqa: E402
import shadow_ledger as sl  # noqa: E402
import sync_worker  # noqa: E402

import config as config_module  # noqa: E402
import schemas  # noqa: E402


# ---------------------------------------------------------------- doubles
class _Publisher:
    def __init__(self):
        self.events = []
        self.errors = []

    @staticmethod
    def sdk_available():
        return True

    def enabled(self):
        return True

    def publish(self, event, **kwargs):
        schemas.verify_event(event)
        self.events.append(event)
        return {"topic": schemas.topic_for(event["eventType"])}

    def publish_error(self, **kwargs):
        self.errors.append(kwargs)
        return True


class _Store:
    def __init__(self, *, fail_recon=False):
        self.reconciliations = []
        self.sync_attempts = []
        self._fail_recon = fail_recon

    def configured(self):
        return True

    def record_reconciliation(self, **kwargs):
        if self._fail_recon:
            raise RuntimeError("database down")
        self.reconciliations.append(kwargs)
        return {"reconciliationId": "r-1", "verdict": kwargs["verdict"]}

    def record_sync_attempt(self, **kwargs):
        self.sync_attempts.append(kwargs)
        return {"syncId": "s-1"}


class _Primary:
    def __init__(self, entry=None, occurrences=0, raises=False):
        self._entry = entry
        self._occurrences = occurrences
        self._raises = raises

    def configured(self):
        return True

    def find(self, canonical):
        if self._raises:
            raise RuntimeError("connection refused")
        return self._entry, self._occurrences


def _config():
    saved = {k: os.environ.get(k) for k in ("FNB_ENVIRONMENT", "KORENET_REGION")}
    os.environ["FNB_ENVIRONMENT"] = "production"
    os.environ["KORENET_REGION"] = "southafricanorth"
    try:
        return config_module.load_config()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


_CANONICAL = {
    "schemaVersion": "1.0.0",
    "bankId": "FNB",
    "environment": "production",
    "sourceNodeId": "bank",
    "destinationNodeId": "korenet",
    "bankTransactionId": "FNB-TXN-0001",
    "uetr": "3f2d6f2e-5b4a-4c1d-9a2b-7e6f5d4c3b2a",
    "endToEndId": "E2E-1",
    "accountId": "62792142095",
    "valueDate": "2026-09-12",
    "amount": "1500.500000",
    "currency": "ZAR",
    "direction": "CREDIT",
    "bankState": "BOOKED",
    "eventTimestamp": "2026-09-12T10:15:00+00:00",
}

_PRIMARY_MATCH = {
    "entryId": "ULB-abc",
    "amount": "1500.50",
    "currency": "ZAR",
    "direction": "CREDIT",
    "uetr": _CANONICAL["uetr"],
    "eventTimestamp": "2026-09-12T10:15:00+00:00",
}


def _event(**overrides):
    payload = {
        "shadowId": "11111111-1111-4111-8111-111111111111",
        "idempotencyKey": "k" * 64,
        "canonical": dict(_CANONICAL),
        "rawPayloadSha256": "a" * 64,
    }
    payload.update(overrides.pop("payload", {}))
    return schemas.build_event(
        event_type=overrides.pop(
            "event_type", schemas.LEDGER_TRANSACTION_CANONICALIZED
        ),
        producer="fnb-agent-node",
        environment=overrides.pop("environment", "production"),
        bank_id=overrides.pop("bank_id", "FNB"),
        node_id="node-1",
        correlation_id="c-1",
        payload=payload,
    )


def _worker(*, primary=None, store=None, publisher=None):
    return sync_worker.LedgerSyncWorker(
        _config(),
        publisher=publisher or _Publisher(),
        store=store or _Store(),
        primary=primary or _Primary(),
    )


# ---------------------------------------------------------------- happy path
def test_canonicalization_preserves_transaction_correlation_keys():
    canonical = sl.canonicalize(
        {
            **_CANONICAL,
            "correlationId": "transaction-1",
            "externalReference": "bank-ref-1",
        },
        bank_id="FNB",
        environment="production",
        source_node_id="bank",
        destination_node_id="korenet",
    )
    assert canonical["correlationId"] == "transaction-1"
    assert canonical["externalReference"] == "bank-ref-1"
    assert (
        sl.canonicalize(
            _CANONICAL,
            bank_id="FNB",
            environment="production",
            source_node_id="bank",
            destination_node_id="korenet",
        )["correlationId"]
        is None
    )


def test_matched_reconciliation_completes_and_emits_reconciled():
    publisher, store = _Publisher(), _Store()
    worker = _worker(
        primary=_Primary(_PRIMARY_MATCH, 1), store=store, publisher=publisher
    )
    result = worker.process(_event())

    assert result["action"] == "complete"
    assert result["verdict"] == "MATCHED"
    assert store.reconciliations[0]["verdict"] == "MATCHED"
    assert publisher.events[0]["eventType"] == schemas.LEDGER_TRANSACTION_RECONCILED


def test_matched_reconciliation_never_claims_a_posting_occurred():
    """MATCHED means the books agree. It must not imply this worker posted
    anything — it has no posting authority at all."""
    publisher = _Publisher()
    _worker(primary=_Primary(_PRIMARY_MATCH, 1), publisher=publisher).process(_event())
    payload = publisher.events[0]["payload"]
    assert payload["posted"] is False
    assert "no funds moved" in payload["note"]


# ---------------------------------------------------------------- mismatches
def test_missing_from_primary_is_reported_as_missing():
    store = _Store()
    result = _worker(primary=_Primary(None, 0), store=store).process(_event())
    assert result["verdict"] == "MISSING"
    assert store.reconciliations[0]["verdict"] == "MISSING"


def test_duplicate_in_primary_is_reported_as_duplicate():
    result = _worker(primary=_Primary(_PRIMARY_MATCH, 3)).process(_event())
    assert result["verdict"] == "DUPLICATE"


def test_amount_mismatch_emits_mismatch_event_not_reconciled():
    publisher = _Publisher()
    primary = _Primary({**_PRIMARY_MATCH, "amount": "1500.51"}, 1)
    result = _worker(primary=primary, publisher=publisher).process(_event())

    assert result["verdict"] == "AMOUNT_MISMATCH"
    assert publisher.events[0]["eventType"] == schemas.LEDGER_RECONCILIATION_MISMATCH
    assert publisher.events[0]["payload"]["difference"]["amount"]


def test_mismatch_is_never_recorded_as_a_successful_posting():
    store = _Store()
    primary = _Primary({**_PRIMARY_MATCH, "currency": "USD"}, 1)
    _worker(primary=primary, store=store).process(_event())
    assert store.sync_attempts[0]["outcome"] != "POSTED"
    assert store.sync_attempts[0]["failure_code"] == "CURRENCY_MISMATCH"


@pytest.mark.parametrize(
    "primary,verdict,expected_attempts",
    [
        (_Primary(_PRIMARY_MATCH, 1), "MATCHED", 0),
        (_Primary(None, 0), "MISSING", 1),
        (_Primary({**_PRIMARY_MATCH, "amount": "9.99"}, 1), "AMOUNT_MISMATCH", 1),
        (_Primary(_PRIMARY_MATCH, 4), "DUPLICATE", 1),
    ],
)
def test_no_path_records_outcome_posted(primary, verdict, expected_attempts):
    """The worker holds no posting authority, so POSTED must be unreachable
    regardless of the reconciliation result.

    The attempt count is asserted because a matched observation now records no
    sync attempt at all: without it, ``all(...)`` over an empty list would pass
    vacuously and this guard would silently stop proving anything.
    """
    store = _Store()
    result = _worker(primary=primary, store=store).process(_event())
    assert result["verdict"] == verdict
    assert len(store.sync_attempts) == expected_attempts
    assert [a["outcome"] for a in store.sync_attempts] == [
        "REJECTED"
    ] * expected_attempts
    assert "POSTED" not in {a["outcome"] for a in store.sync_attempts}
    assert store.reconciliations[0]["verdict"] == verdict


# ---------------------------------------------------------------- settlement
def test_schema_violation_is_dead_lettered_not_retried():
    publisher = _Publisher()
    event = _event()
    event["payload"]["canonical"]["amount"] = "999999.00"  # breaks payloadHash
    result = _worker(publisher=publisher).process(event)

    assert result["action"] == "deadletter"
    assert result["reason"] == "schema-violation"
    assert publisher.errors[0]["error_code"] == "FNB_SYNC_SCHEMA_VIOLATION"


def test_incomplete_payload_is_dead_lettered():
    event = _event(payload={"shadowId": None})
    assert _worker().process(event)["action"] == "deadletter"


def test_ledger_outage_abandons_for_redelivery_rather_than_dead_lettering():
    """A transient infrastructure failure must not destroy the event."""
    result = _worker(primary=_Primary(raises=True)).process(_event())
    assert result["action"] == "abandon"
    assert result["reason"] == "ledger-unavailable"


def test_poison_message_is_dead_lettered_after_the_attempt_threshold():
    publisher = _Publisher()
    result = _worker(publisher=publisher).process(
        _event(), delivery_count=sync_worker.MAX_DELIVERY_ATTEMPTS + 1
    )
    assert result["action"] == "deadletter"
    assert result["reason"] == "poison-message"
    assert publisher.errors[0]["error_code"] == "FNB_SYNC_POISON_MESSAGE"


def test_unpersisted_verdict_abandons_so_the_event_is_not_lost():
    store = _Store(fail_recon=True)
    result = _worker(primary=_Primary(_PRIMARY_MATCH, 1), store=store).process(_event())
    assert result["action"] == "abandon"


def test_every_outcome_settles_the_message_exactly_once():
    """No branch may fall through: an unsettled lock silently returns the message
    to the queue, which is suppressed error handling."""
    cases = [
        (_event(), _Primary(_PRIMARY_MATCH, 1), 1),
        (_event(), _Primary(None, 0), 1),
        (_event(), _Primary(raises=True), 1),
        (_event(), _Primary(_PRIMARY_MATCH, 1), sync_worker.MAX_DELIVERY_ATTEMPTS + 1),
        (_event(payload={"idempotencyKey": None}), _Primary(), 1),
    ]
    for event, primary, attempts in cases:
        result = _worker(primary=primary).process(event, delivery_count=attempts)
        assert result["action"] in ("complete", "abandon", "deadletter")


# ---------------------------------------------------------------- filtering
def test_events_for_another_bank_are_completed_without_processing():
    store = _Store()
    result = _worker(store=store).process(_event(bank_id="ABSA"))
    assert result["action"] == "complete"
    assert store.reconciliations == []


@pytest.mark.parametrize(
    "environment,changes",
    [
        ("qa", {}),
        ("production", {"environment": "qa"}),
        ("production", {"bankId": "ABSA"}),
        ("production", {"bankId": None}),
        ("production", {"environment": None}),
    ],
)
def test_bank_environment_scope_mismatch_never_reaches_ledger(environment, changes):
    store = _Store()
    publisher = _Publisher()
    result = _worker(
        primary=_Primary(raises=True), store=store, publisher=publisher
    ).process(
        _event(
            environment=environment,
            payload={"canonical": {**_CANONICAL, **changes}},
        )
    )
    assert result == {"action": "deadletter", "reason": "bank-event-scope-mismatch"}
    assert store.reconciliations == []
    assert store.sync_attempts == []
    assert publisher.errors[0]["error_code"] == "BANK_EVENT_SCOPE_MISMATCH"


def test_unrelated_event_types_are_completed_without_processing():
    store = _Store()
    result = _worker(store=store).process(_event(event_type=schemas.AGENT_HEARTBEAT))
    assert result["action"] == "complete"
    assert result["reason"] == "not-a-sync-event"
    assert store.reconciliations == []


def test_worker_never_raises_into_the_receive_loop():
    """An exception here would leave the peek-lock to expire silently."""
    for event in ({}, {"eventType": "x"}, _event(payload={"canonical": {}})):
        result = _worker().process(event)
        assert "action" in result


# ---------------------------------------------------------------- read-only
def test_primary_reader_reports_unconfigured_without_a_connection_string():
    reader = sync_worker.PrimaryLedgerReader(connection_string="")
    assert reader.configured() is False
    with pytest.raises(RuntimeError):
        reader.find(dict(_CANONICAL))


def test_primary_reader_returns_nothing_without_a_usable_reference():
    reader = sync_worker.PrimaryLedgerReader(connection_string="postgresql://x/y")
    canonical = {
        **_CANONICAL,
        "uetr": None,
        "bankTransactionId": None,
        "endToEndId": None,
    }
    assert reader.find(canonical) == (None, 0)


def test_timestamp_normaliser_is_public_api():
    assert sl.normalise_timestamp("2026-09-12T10:15:00Z").tzinfo is not None


class _ReaderCursor:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self

    def execute(self, statement, parameters=None):
        self.calls.append((statement, parameters))

    def fetchone(self):
        return "korenet_fabric", 'public."LedgerEntries"'

    def fetchall(self):
        return self.rows


@pytest.mark.parametrize(
    "relation,column",
    [
        ("public.linked_bank_accounts", "id"),
        ("public.linked_bank_accounts", "kore_id"),
        ("public.linked_bank_accounts", "vault_id"),
        ("public.linked_bank_accounts", "account_number"),
        ("public.linked_bank_accounts", "currency"),
        ('public."Vaults"', '"Id"'),
        ('public."Vaults"', '"Currency"'),
        ("railsync.bank_vault_binding", "vault_id"),
        ("railsync.bank_vault_binding", "bank_id"),
        ("railsync.bank_vault_binding", "environment"),
        ("railsync.bank_vault_binding", "node_id"),
        ("railsync.bank_vault_binding", "currency"),
        ("railsync.bank_vault_binding", "revoked_at"),
        ("railsync.bank_vault_binding", "permissions"),
    ],
)
def test_reader_readiness_checks_each_destination_column(monkeypatch, relation, column):
    class UnavailableColumnCursor(_ReaderCursor):
        def execute(self, statement, parameters=None):
            super().execute(statement, parameters)
            if (
                isinstance(statement, str)
                and f"FROM {relation} WHERE false" in statement
            ):
                assert column in statement.split("FROM")[0]
                raise PermissionError("sensitive database diagnostic")

    cursor = UnavailableColumnCursor([])
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")
    monkeypatch.setattr(reader, "_connect", lambda: cursor)
    ready, detail = reader.verify()
    assert ready is False
    assert relation in detail
    assert "PermissionError" in detail
    assert "sensitive" not in detail
    assert any(call[0] == "SET TRANSACTION READ ONLY" for call in cursor.calls)


def test_reader_readiness_requires_all_destination_dependencies(monkeypatch):
    cursor = _ReaderCursor([])
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")
    monkeypatch.setattr(reader, "_connect", lambda: cursor)
    assert reader.verify()[0] is True
    probes = [
        statement
        for statement, _ in cursor.calls
        if isinstance(statement, str) and "WHERE false" in statement
    ]
    assert len(probes) == 3
    assert all(statement.startswith("SELECT") for statement in probes)
    assert "vault_id" in probes[-1]


@pytest.mark.parametrize(
    "keys,expected",
    [
        ({"uetr": "u-1", "correlationId": "c-1", "externalReference": "e-1"}, "u-1"),
        ({"correlationId": "c-1", "externalReference": "e-1"}, "c-1"),
        ({"externalReference": "e-1"}, "e-1"),
    ],
)
def test_reader_tries_identifiers_in_priority_order(monkeypatch, keys, expected):
    cursor = _ReaderCursor([])
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")
    monkeypatch.setattr(reader, "_connect", lambda: cursor)
    assert reader.find(keys) == (None, 0)
    assert cursor.calls[2][1] == (expected,)
    assert [call[1] for call in cursor.calls[2:]] == [
        (value,) for value in keys.values()
    ]
    assert len(cursor.calls) == 2 + len(keys)
    assert "READ ONLY" in cursor.calls[0][0]


def test_reader_rejects_shadow_mirror_as_primary():
    reader = sync_worker.PrimaryLedgerReader(
        "postgresql://test/korenet_fabric", "public.ShadowLedgerEntries"
    )
    with pytest.raises(
        sync_worker.LedgerReferenceError, match="canonical LedgerEntries"
    ):
        reader.find({"uetr": "u-1"})


class _MisconfiguredPrimary:
    """Raises the configuration error the live ConfigMap value produces."""

    def __init__(self, reference="korenet_fabric:CoreLedger"):
        self.reference = reference

    def configured(self):
        return True

    def find(self, canonical):
        raise sync_worker.LedgerReferenceError(
            "primary ledger reference is not the canonical LedgerEntries relation"
        )


def test_misconfigured_ledger_reference_is_dead_lettered_not_retried():
    """Redelivery cannot repair configuration.

    Treating it as a transient outage burns the whole delivery budget and then
    dead-letters under `ledger-unavailable`, which points the operator at the
    database rather than at FNB_LEDGER_REFERENCE.
    """
    store = _Store()
    publisher = _Publisher()
    result = _worker(
        primary=_MisconfiguredPrimary(), store=store, publisher=publisher
    ).process(_event())

    assert result == {
        "action": "deadletter",
        "reason": "ledger-reference-misconfigured",
    }
    assert publisher.errors[0]["error_code"] == "FNB_SYNC_LEDGER_REFERENCE_INVALID"
    assert (
        publisher.errors[0]["context"]["configuredReference"]
        == "korenet_fabric:CoreLedger"
    )
    assert store.sync_attempts[0]["outcome"] == "DEAD_LETTERED"
    assert store.sync_attempts[0]["failure_code"] == "LEDGER_REFERENCE_INVALID"
    assert store.reconciliations == []


def test_transient_ledger_failure_is_still_abandoned_for_redelivery():
    """The permanent-vs-transient split must not swallow real outages."""
    store = _Store()
    result = _worker(primary=_Primary(raises=True), store=store).process(_event())
    assert result["action"] == "abandon"
    assert result["reason"] == "ledger-unavailable"
    assert store.sync_attempts[0]["outcome"] == "RETRYABLE_FAILURE"


def test_reader_exposes_configured_reference_without_connecting():
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")
    assert reader.reference == 'korenet_fabric:public."LedgerEntries"'


def test_identifier_conflict_is_persisted_as_exception_without_posting():
    store = _Store()
    entry = {
        **_PRIMARY_MATCH,
        "reconciliationException": {
            "reason": "IDENTIFIER_CONFLICT",
            "fields": ["correlationId"],
        },
    }
    result = _worker(primary=_Primary(entry, 1), store=store).process(_event())
    assert result["verdict"] == "REFERENCE_MISMATCH"
    assert store.reconciliations[0]["difference"]["reason"] == "IDENTIFIER_CONFLICT"
    assert store.sync_attempts[0]["outcome"] == "REJECTED"


def test_matched_observation_records_reconciliation_not_posting():
    store = _Store()
    publisher = _Publisher()
    result = _worker(
        primary=_Primary(_PRIMARY_MATCH, 1), store=store, publisher=publisher
    ).process(_event())
    assert result["verdict"] == "MATCHED"
    assert store.reconciliations[0]["verdict"] == "MATCHED"
    assert store.sync_attempts == []
    assert publisher.events[-1]["payload"]["posted"] is False


def _ledger_row(**changes):
    values = dict(
        entry_id="ledger-1",
        amount="1500.50",
        currency="ZAR",
        entry_type="CREDIT",
        created=sl.normalise_timestamp(_CANONICAL["eventTimestamp"]),
        uetr=_CANONICAL["uetr"],
        correlation="transaction-1",
        external="bank-ref-1",
        kore_id="owner-1",
        account_id="account-1",
        vault_id="vault-1",
    )
    values.update(changes)
    return tuple(values.values())


class _QueryCursor(_ReaderCursor):
    def __init__(self, responses):
        super().__init__([])
        self.responses = iter(responses)

    def fetchall(self):
        return next(self.responses)


def _reader_result(monkeypatch, canonical, responses):
    cursor = _QueryCursor(responses)
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")
    monkeypatch.setattr(reader, "_connect", lambda: cursor)
    return reader.find(canonical), cursor


def test_canonical_credit_requires_unique_destination_binding(monkeypatch):
    (entry, count), cursor = _reader_result(
        monkeypatch, _CANONICAL, [[_ledger_row()], [("account-1",)]]
    )
    assert count == 1
    assert "reconciliationException" not in entry
    assert entry["koreId"] != entry["targetAccountId"] != entry["destinationVaultId"]
    assert cursor.calls[-1][1][:4] == (
        "owner-1",
        "vault-1",
        "account-1",
        _CANONICAL["accountId"],
    )
    assert "AND linked.id = %s" in cursor.calls[-1][0]
    assert "OR linked.vault_id" not in cursor.calls[-1][0]


@pytest.mark.parametrize("bindings", [[], [("account-1",), ("account-2",)]])
def test_absent_or_ambiguous_destination_never_matches(monkeypatch, bindings):
    (entry, _), _ = _reader_result(monkeypatch, _CANONICAL, [[_ledger_row()], bindings])
    result = _worker(primary=_Primary(entry, 1)).process(_event())
    assert result["verdict"] == "REFERENCE_MISMATCH"


@pytest.mark.parametrize(
    "candidates", [[], [("other-entry",)], [("ledger-1",), ("other-entry",)]]
)
def test_weaker_identifier_must_uniquely_resolve_to_same_entry(monkeypatch, candidates):
    (entry, _), cursor = _reader_result(
        monkeypatch,
        {**_CANONICAL, "correlationId": "transaction-1"},
        [[_ledger_row()], candidates],
    )
    assert entry["reconciliationException"]["reason"] == "IDENTIFIER_CONFLICT"
    assert len(cursor.calls) == 4


@pytest.mark.parametrize(
    "key,column", [("correlationId", "correlation"), ("externalReference", "external")]
)
def test_fallback_match_uses_selected_key_not_unrelated_bank_transaction_id(
    monkeypatch, key, column
):
    canonical = {**_CANONICAL, "uetr": None, key: "ref-1"}
    (entry, count), _ = _reader_result(
        monkeypatch,
        canonical,
        [[_ledger_row(uetr=None, **{column: "ref-1"})], [("account-1",)]],
    )
    canonical["eventTimestamp"] = sl.normalise_timestamp(canonical["eventTimestamp"])
    assert sl.reconcile(canonical, entry, duplicates=count)[0] == "MATCHED"


def test_duplicate_entries_are_not_collapsed_or_destination_filtered(monkeypatch):
    (entry, count), cursor = _reader_result(
        monkeypatch, _CANONICAL, [[_ledger_row(), _ledger_row(entry_id="ledger-2")]]
    )
    assert count == 2
    assert len(cursor.calls) == 3
    assert (
        _worker(primary=_Primary(entry, count)).process(_event())["verdict"]
        == "DUPLICATE"
    )


def test_unresolved_uetr_fallback_reports_conflict_not_false_match(monkeypatch):
    (entry, count), cursor = _reader_result(
        monkeypatch,
        {**_CANONICAL, "correlationId": "transaction-1"},
        [[], [_ledger_row(uetr="11111111-2222-4333-8444-555555555555")], []],
    )
    assert count == 1
    assert entry["matchedBy"] == "correlationId"
    assert entry["reconciliationException"]["reason"] == "IDENTIFIER_CONFLICT"
    assert [call[1] for call in cursor.calls[2:4]] == [
        (_CANONICAL["uetr"],),
        ("transaction-1",),
    ]


def test_unresolved_correlation_falls_back_to_external_reference(monkeypatch):
    (entry, count), _ = _reader_result(
        monkeypatch,
        {
            **_CANONICAL,
            "uetr": None,
            "correlationId": "unresolved",
            "externalReference": "bank-ref-1",
        },
        [[], [_ledger_row(uetr=None)], []],
    )
    assert count == 1
    assert entry["matchedBy"] == "externalReference"
    assert entry["reconciliationException"]["reason"] == "IDENTIFIER_CONFLICT"


@pytest.mark.parametrize(
    "keys,changes,matched_by",
    [
        ({"correlationId": "transaction-1"}, {"uetr": None}, "correlationId"),
        (
            {
                "uetr": None,
                "correlationId": "missing",
                "externalReference": "bank-ref-1",
            },
            {"uetr": None, "correlation": None},
            "externalReference",
        ),
    ],
)
def test_fallback_accepts_absent_stronger_identifier_not_conflicting_one(
    monkeypatch, keys, changes, matched_by
):
    canonical = {**_CANONICAL, **keys}
    (entry, count), _ = _reader_result(
        monkeypatch, canonical, [[], [_ledger_row(**changes)], [("account-1",)]]
    )
    assert count == 1
    assert entry["matchedBy"] == matched_by
    assert "reconciliationException" not in entry
    canonical["eventTimestamp"] = sl.normalise_timestamp(canonical["eventTimestamp"])
    assert sl.reconcile(canonical, entry, duplicates=count)[0] == "MATCHED"


def test_ambiguous_uetr_never_falls_back_to_weaker_identifier(monkeypatch):
    (entry, count), cursor = _reader_result(
        monkeypatch,
        {**_CANONICAL, "correlationId": "transaction-1"},
        [[_ledger_row(), _ledger_row(entry_id="ledger-2")]],
    )
    assert count == 2
    assert len(cursor.calls) == 3
    assert entry["matchedBy"] == "uetr"


def test_reader_against_isolated_postgres():
    port = os.environ.get("FNB_LOCAL_TEST_POSTGRES_PORT")
    if not port:
        pytest.skip("Requires disposable loopback PostgreSQL configured for this test")
    import psycopg2

    connection = psycopg2.connect(
        host="127.0.0.1", port=int(port), user="postgres", dbname="korenet_fabric"
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE SCHEMA railsync;
                CREATE TABLE public."LedgerEntries" (
                    "Id" text, "Amount" numeric(28,8), "Currency" text,
                    "EntryType" text, "CreatedAtUtc" timestamptz, "Uetr" text,
                    "CorrelationId" text, "ExternalReference" text, "KoreId" text,
                    "TargetAccountId" text, "DestinationVaultId" text,
                    "IsDeleted" boolean DEFAULT false
                );
                CREATE TABLE public.linked_bank_accounts (
                    id text, kore_id text, vault_id text, account_number text, currency text
                );
                CREATE TABLE public."Vaults" ("Id" text, "Currency" text);
                CREATE TABLE railsync.bank_vault_binding (
                    vault_id text, bank_id text, environment text, node_id text,
                    currency text, revoked_at timestamptz, permissions text[]
                );
                INSERT INTO public."Vaults" VALUES ('vault-1', 'ZAR');
                INSERT INTO public.linked_bank_accounts
                    VALUES ('account-1', 'owner-1', 'vault-1', '62792142095', 'ZAR');
                INSERT INTO railsync.bank_vault_binding
                    VALUES ('vault-1', 'FNB', 'production', 'korenet', 'ZAR', NULL, ARRAY['RECONCILE']);
            """)
            cursor.execute(
                """INSERT INTO public."LedgerEntries"
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false)""",
                _ledger_row(),
            )
        connection.commit()
        reader = sync_worker.PrimaryLedgerReader(connection.dsn)
        assert reader.verify()[0] is True
        entry, occurrences = reader.find(_CANONICAL)
        assert occurrences == 1
        assert "reconciliationException" not in entry
        canonical = {
            **_CANONICAL,
            "eventTimestamp": sl.normalise_timestamp(_CANONICAL["eventTimestamp"]),
        }
        assert sl.reconcile(canonical, entry, duplicates=occurrences)[0] == "MATCHED"
        with connection.cursor() as cursor:
            cursor.execute('UPDATE public."LedgerEntries" SET "Uetr" = NULL')
        connection.commit()
        fallback_event = {**canonical, "correlationId": "transaction-1"}
        fallback, count = reader.find(fallback_event)
        assert fallback["matchedBy"] == "correlationId"
        assert sl.reconcile(fallback_event, fallback, duplicates=count)[0] == "MATCHED"
        with connection.cursor() as cursor:
            cursor.execute(
                'UPDATE public."LedgerEntries" SET "Uetr" = %s', (_CANONICAL["uetr"],)
            )
        connection.commit()
        unresolved, count = reader.find(
            {**_CANONICAL, "uetr": "unknown", "correlationId": "transaction-1"}
        )
        assert count == 1
        assert unresolved["reconciliationException"]["reason"] == "IDENTIFIER_CONFLICT"
        conflict, _ = reader.find({**_CANONICAL, "externalReference": "conflicting"})
        assert conflict["reconciliationException"]["reason"] == "IDENTIFIER_CONFLICT"
        with connection.cursor() as cursor:
            cursor.execute(
                'UPDATE public."LedgerEntries" SET "TargetAccountId" = %s', ("vault-1",)
            )
        connection.commit()
        mismatch, _ = reader.find(_CANONICAL)
        assert (
            mismatch["reconciliationException"]["reason"]
            == "DESTINATION_UNRESOLVED_OR_AMBIGUOUS"
        )
        with connection.cursor() as cursor:
            cursor.execute(
                'UPDATE public."LedgerEntries" SET "TargetAccountId" = %s',
                ("account-1",),
            )
            cursor.execute(
                "UPDATE public.linked_bank_accounts SET kore_id = 'different-owner'"
            )
        connection.commit()
        mismatch, _ = reader.find(_CANONICAL)
        assert (
            mismatch["reconciliationException"]["reason"]
            == "DESTINATION_UNRESOLVED_OR_AMBIGUOUS"
        )
    finally:
        connection.close()


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"entry_type": "DEBIT"}, "INBOUND_CREDIT_REQUIRED"),
        ({"entry_type": "MEMO"}, "INBOUND_CREDIT_REQUIRED"),
        ({"kore_id": ""}, "DESTINATION_UNRESOLVED"),
        ({"account_id": ""}, "DESTINATION_UNRESOLVED"),
        ({"vault_id": None}, "DESTINATION_UNRESOLVED"),
    ],
)
def test_direction_and_complete_destination_are_required(monkeypatch, changes, reason):
    (entry, _), cursor = _reader_result(
        monkeypatch, _CANONICAL, [[_ledger_row(**changes)]]
    )
    assert entry["reconciliationException"]["reason"] == reason
    assert len(cursor.calls) == 3


def test_account_amount_and_bank_ids_are_not_counterpart_keys(monkeypatch):
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")

    def unexpected_connection():
        pytest.fail("non-correlation fields must not start a ledger lookup")

    monkeypatch.setattr(reader, "_connect", unexpected_connection)
    assert reader.find({**_CANONICAL, "uetr": None}) == (None, 0)


def test_all_supplied_identifiers_agree_before_destination_check(monkeypatch):
    canonical = {
        **_CANONICAL,
        "correlationId": "transaction-1",
        "externalReference": "bank-ref-1",
    }
    (entry, count), cursor = _reader_result(
        monkeypatch,
        canonical,
        [[_ledger_row()], [("ledger-1",)], [("ledger-1",)], [("account-1",)]],
    )
    assert count == 1
    assert "reconciliationException" not in entry
    assert [call[1] for call in cursor.calls[2:5]] == [
        (_CANONICAL["uetr"],),
        ("transaction-1",),
        ("bank-ref-1",),
    ]


def _sequenced(stream, number, **overrides):
    event = _event(**overrides)
    event["streamId"] = stream
    event["sequenceNumber"] = number
    return event


def test_tracker_admits_anything_without_a_sequence():
    assert sync_worker.SequenceTracker().inspect(_event())["verdict"] == "unsequenced"


def test_tracker_accepts_the_first_sequence_it_sees():
    assert (
        sync_worker.SequenceTracker().inspect(_sequenced("s", 100))["verdict"] == "ok"
    )


def test_tracker_reports_the_missing_numbers_rather_than_accepting_103():
    tracker = sync_worker.SequenceTracker()
    for number in (100, 101):
        tracker.record(_sequenced("s", number))
    assert tracker.inspect(_sequenced("s", 103)) == {
        "verdict": "gap",
        "expected": 102,
        "received": 103,
        "missing": [102],
    }


def test_tracker_treats_an_already_seen_sequence_as_replay():
    tracker = sync_worker.SequenceTracker()
    tracker.record(_sequenced("s", 100))
    assert tracker.inspect(_sequenced("s", 100))["verdict"] == "replay"


def test_tracker_keeps_streams_independent():
    tracker = sync_worker.SequenceTracker()
    tracker.record(_sequenced("a", 500))
    assert tracker.inspect(_sequenced("b", 1))["verdict"] == "ok"


def test_tracker_watermark_only_moves_forward():
    tracker = sync_worker.SequenceTracker()
    tracker.record(_sequenced("s", 100))
    tracker.record(_sequenced("s", 99))
    assert tracker.highest("s") == 100


def test_worker_abandons_a_gap_and_reports_the_missing_sequence():
    worker = _worker()
    assert worker.process(_sequenced("s", 7))["action"] == "complete"
    result = worker.process(_sequenced("s", 9))
    assert result["action"] == "abandon"
    assert result["reason"] == "sequence-gap"


def test_unsequenced_events_are_unaffected_by_the_gap_check():
    assert _worker().process(_event())["action"] == "complete"


def test_tracker_without_a_resolver_starts_blank():
    assert sync_worker.SequenceTracker().highest("s") is None


def test_tracker_recovers_its_watermark_after_a_restart():
    tracker = sync_worker.SequenceTracker(
        resolver=lambda stream: 102 if stream == "s" else None
    )
    assert tracker.highest("s") == 102
    assert tracker.inspect(_sequenced("s", 103))["verdict"] == "ok"
    assert tracker.inspect(_sequenced("s", 105))["verdict"] == "gap"


def test_tracker_resolver_is_consulted_once_per_stream():
    calls = []

    def resolver(stream):
        calls.append(stream)
        return 5

    tracker = sync_worker.SequenceTracker(resolver=resolver)
    tracker.highest("s")
    tracker.highest("s")
    assert calls == ["s"]


def test_tracker_unknown_stream_stays_a_first_sighting():
    tracker = sync_worker.SequenceTracker(resolver=lambda stream: None)
    assert tracker.inspect(_sequenced("new", 40))["verdict"] == "ok"


def test_watermark_resolver_delegates_to_the_store():
    class Highest:
        def highest_sequence(self, stream_id):
            return 77 if stream_id == "s" else None

    resolve = sync_worker.shadow_ledger_watermark(Highest())
    assert resolve("s") == 77
    assert resolve("other") is None


@pytest.mark.parametrize("sequence", [True, 0, -1, "1"])
def test_malformed_sequence_is_rejected_before_lookup(sequence):
    result = _worker().process(_sequenced("s", sequence))
    assert result["action"] == "deadletter"
    assert result["reason"] == "schema-violation"


def test_supplied_invalid_uetr_does_not_fall_back(monkeypatch):
    reader = sync_worker.PrimaryLedgerReader("postgresql://test/korenet_fabric")

    def unexpected_connection():
        pytest.fail("invalid supplied UETR must not fall back to correlationId")

    monkeypatch.setattr(reader, "_connect", unexpected_connection)
    assert reader.find(
        {
            "uetrAsStated": "invalid",
            "uetrValid": False,
            "correlationId": "transaction-1",
        }
    ) == (None, 0)

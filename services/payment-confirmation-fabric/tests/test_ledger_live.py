# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Ledger Live Bridge — authority, truth, reconciliation, nostro, events, API.

Scenario coverage (§27): successful payment, rejected payment, delayed
posting, duplicate message, statement-only confirmation, ledger mismatch,
nostro mismatch, partial settlement, reversal, return, conflicting evidence,
destination-credit confirmation, event replay, KoreNet-minted confirmation.
"""

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import ledger_live as ll  # noqa: E402
from pcf import ledger_recon as lr  # noqa: E402
from pcf import ledger_truth as lt  # noqa: E402
from pcf import nostro  # noqa: E402
from pcf.events import LEDGER_LIVE_EVENTS, LedgerOutbox  # noqa: E402

UETR = "3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607"
A = ll.AuthorityLevel


def _reg(*entries):
    return ll.SourceRegistry(list(entries), config_hash="test")


def _src(
    sid,
    inst,
    channel,
    max_auth=A.DESTINATION_CREDIT_EVIDENCE,
    approved=True,
    until=None,
):
    return ll.SourceRegistration(
        source_id=sid,
        institution_id=inst,
        channel=channel,
        hosting=ll.Hosting.KORENET_HOSTED,
        max_authority=max_auth,
        approval_ref="APR-1" if approved else None,
        attested_until=until,
    )


BANK = _src("wi-sbza", "SBZAZAJJ", ll.ChannelClass.BANK_FILE_CHANNEL)
CLEAR = _src("wi-rtgs", "SAMOS", ll.ChannelClass.CLEARING_SYSTEM)
DEST = _src("wi-jpm", "CHASUS33", ll.ChannelClass.BANK_API_PULL)
CONN = _src("wi-conn", "SBZAZAJJ", ll.ChannelClass.AGENT_RELAY_UNSIGNED)
REG = _reg(BANK, CLEAR, DEST, CONN)


def ev(evidence, etype, source=None, inst=None, reg=REG, **kw):
    kw.setdefault("uetr", UETR)
    return ll.build_event(
        evidence_type=evidence,
        event_type=etype,
        payload={"k": kw, "e": evidence.value, "t": etype.value},
        source_system=f"test.{evidence.value}",
        source_id=source,
        registry=reg,
        institution_id=inst,
        **kw,
    )


def test_ledger_store_restart_recovers_sql_evidence_without_rewriting_or_emitting():
    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        tenant_id="original-tenant",
    )
    writes = []

    def persisted(**keys):
        if (
            keys.get("ledger_event_id") == original.ledger_event_id
            or keys.get("uetr") == UETR
        ):
            return [original]
        return []

    restarted = ll.LedgerEventStore(
        writer=lambda event: writes.append(event), reader=persisted
    )
    assert restarted.get(original.ledger_event_id).to_dict() == original.to_dict()
    assert restarted.related(uetr=UETR)[0].to_dict() == original.to_dict()
    assert not writes
    assert len(restarted) == 0


def test_ledger_store_sql_failure_does_not_return_cached_evidence():
    original = ev(ll.EvidenceType.CAMT053_STATEMENT, ll.LedgerEventType.ENTRY_POSTED)

    def unavailable(**keys):
        raise RuntimeError("SQL read unavailable")

    store = ll.LedgerEventStore(writer=lambda event: True, reader=unavailable)
    store.ingest(original)
    with pytest.raises(RuntimeError, match="SQL read unavailable"):
        store.related(uetr=UETR)
    with pytest.raises(RuntimeError, match="SQL read unavailable"):
        store.get(original.ledger_event_id)


def test_sql_duplicate_after_restart_returns_the_original_persisted_event():
    from dataclasses import replace

    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        amount="1.00",
    )
    replay = replace(
        original,
        audit_id="new-delivery-audit",
        received_timestamp="2026-10-12T01:00:00Z",
        event_timestamp="2026-10-12T01:00:00Z",
        amount="1.000000",
    )
    reads = []

    def reader(**keys):
        reads.append(keys)
        return [original]

    store = ll.LedgerEventStore(writer=lambda event: False, reader=reader)
    result = store.ingest(replay)
    assert result.duplicate and not result.accepted
    assert result.event is original
    assert reads == [{"ledger_event_id": original.ledger_event_id}]
    assert len(store) == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("payload_hash", "f" * 64),
        ("source_system", "different-source"),
        ("source_authority_level", int(A.RECONCILED_FINAL)),
        ("tenant_id", "different-tenant"),
        ("uetr", "different-uetr"),
        ("currency", "different-currency"),
        ("amount", "2.00"),
    ],
)
def test_duplicate_identity_cannot_hide_changed_evidence(field, value):
    from dataclasses import replace

    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        amount="1.00",
    )
    changed = replace(original, **{field: value})
    store = ll.LedgerEventStore(
        writer=lambda event: False, reader=lambda **keys: [original]
    )
    with pytest.raises(RuntimeError, match="conflicting"):
        store.ingest(changed)
    assert len(store) == 0


def test_sql_duplicate_failure_cannot_fall_back_to_the_submitted_event():
    original = ev(ll.EvidenceType.CAMT053_STATEMENT, ll.LedgerEventType.ENTRY_POSTED)
    store = ll.LedgerEventStore(writer=lambda event: False, reader=lambda **keys: [])
    with pytest.raises(RuntimeError, match="could not be recovered"):
        store.ingest(original)


def test_cached_duplicate_cannot_hide_conflicting_payload_hash():
    from dataclasses import replace

    original = ev(ll.EvidenceType.CAMT053_STATEMENT, ll.LedgerEventType.ENTRY_POSTED)
    store = ll.LedgerEventStore()
    assert store.ingest(original).accepted
    with pytest.raises(RuntimeError, match="conflicting"):
        store.ingest(replace(original, payload_hash="f" * 64))
    assert store.get(original.ledger_event_id) is original


def test_sql_ledger_reader_binds_tenant_and_preserves_exact_persisted_metadata():
    from pcf.ledger_store_mssql import _COLUMNS, READ_SQL, MssqlLedgerReader

    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        tenant_id="original-tenant",
    )
    values = original.to_dict()
    values["Amount"] = Decimal("1.000000000000000001")

    class Database:
        statements = []
        closed = False

        def cursor(self):
            return self

        def execute(self, statement, *parameters):
            self.statements.append((statement, parameters))
            return self

        def fetchone(self):
            return ("test-ledger",)

        def fetchall(self):
            return [tuple(values[column] for column in _COLUMNS)]

        def close(self):
            self.closed = True

    database = Database()
    reader = MssqlLedgerReader(
        lambda: database, "original-tenant", lambda *args: None, "test-ledger"
    )
    restored = reader(uetr=UETR)[0]
    assert restored.ledger_event_id == original.ledger_event_id
    assert restored.source_authority_level == original.source_authority_level
    assert restored.payload_hash == original.payload_hash
    assert restored.amount == "1.000000000000000001"
    assert database.statements[-1] == (
        READ_SQL,
        ("original-tenant", None, None, UETR, None, None, None, None),
    )
    assert UETR not in READ_SQL and "original-tenant" not in READ_SQL
    assert database.closed


@pytest.mark.parametrize(
    "field,value",
    [
        ("TenantId", "wrong-tenant"),
        ("Amount", 1.1),
        ("SourceAuthorityLevel", True),
        ("PayloadHash", "invalid"),
    ],
)
def test_sql_ledger_reader_rejects_invalid_persisted_records_and_reports_sanitized_failure(
    field, value
):
    from pcf.ledger_store_mssql import _COLUMNS, MssqlLedgerReader

    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        tenant_id="original-tenant",
    )
    values = original.to_dict()
    values[field] = value
    errors = []

    class Database:
        def cursor(self):
            return self

        def execute(self, statement, *parameters):
            return self

        def fetchone(self):
            return ("test-ledger",)

        def fetchall(self):
            return [tuple(values[column] for column in _COLUMNS)]

        def close(self):
            pass

    reader = MssqlLedgerReader(
        Database, "original-tenant", lambda *error: errors.append(error), "test-ledger"
    )
    with pytest.raises(RuntimeError, match="could not be verified"):
        reader(uetr=UETR)
    assert errors[0][0] == "PCF_LEDGER_EVIDENCE_READ_FAILED"
    assert errors[0][1]


def test_sql_ledger_reader_rejects_wrong_database_before_reading_evidence():
    from pcf.ledger_store_mssql import MssqlLedgerReader

    statements = []
    errors = []

    class Database:
        def cursor(self):
            return self

        def execute(self, statement, *parameters):
            statements.append(statement)
            return self

        def fetchone(self):
            return ("wrong-database",)

        def close(self):
            pass

    reader = MssqlLedgerReader(
        Database, "original-tenant", lambda *error: errors.append(error), "test-ledger"
    )
    with pytest.raises(RuntimeError, match="could not be verified"):
        reader(uetr=UETR)
    assert statements == ["SELECT DB_NAME()"]
    assert errors[0][0] == "PCF_LEDGER_EVIDENCE_READ_FAILED"


@pytest.mark.parametrize("tenant", [None, "wrong-tenant"])
def test_ledger_ingest_cannot_persist_events_outside_its_sql_reader_tenant(tenant):
    from pcf.ledger_store_mssql import MssqlLedgerReader

    writes = []
    reader = MssqlLedgerReader(lambda: None, "original-tenant", lambda *args: None)
    store = ll.LedgerEventStore(
        writer=lambda event: writes.append(event), reader=reader
    )
    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        tenant_id=tenant,
    )
    with pytest.raises(ValueError, match="tenant does not match"):
        store.ingest(original)
    assert not writes and len(store) == 0


E, T = ll.EvidenceType, ll.LedgerEventType


def test_evidence_source_defaults_to_mssql(monkeypatch):
    from pcf import mssql_source, source_factory

    monkeypatch.delenv("PCF_DB_PROVIDER", raising=False)
    assert source_factory.provider() == "mssql"
    assert source_factory.adapter() is mssql_source


@pytest.mark.parametrize("provider", ["postgres", "", "unknown"])
def test_evidence_source_rejects_unapproved_provider(monkeypatch, provider):
    from pcf import source_factory

    monkeypatch.setenv("PCF_DB_PROVIDER", provider)
    with pytest.raises(RuntimeError, match="fail closed"):
        source_factory.adapter()


def test_evidence_source_never_falls_back_to_postgres(monkeypatch):
    from pcf import mssql_source, source_factory

    monkeypatch.delenv("PCF_DB_PROVIDER", raising=False)
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "legacy-source")
    monkeypatch.setattr(mssql_source, "resolve_dsn", lambda: None)
    assert not source_factory.has_dsn()
    with pytest.raises(RuntimeError, match="no MSSQL connection string"):
        source_factory.connect()


# --------------------------------------------------------------- schema/authority


def test_ledger_event_has_full_canonical_schema():
    e = ev(E.INSTRUCTION_RECORD, T.SUBMITTED, amount="100")
    d = e.to_dict()
    for f in (
        "LedgerEventId",
        "CorrelationId",
        "UETR",
        "InstructionId",
        "PaymentId",
        "SettlementId",
        "ExternalReference",
        "KoreId",
        "TenantId",
        "InstitutionId",
        "AccountId",
        "LedgerId",
        "LedgerType",
        "SourceSystem",
        "SourceNode",
        "SourceAgent",
        "SourceJurisdiction",
        "EventType",
        "DebitCreditIndicator",
        "Currency",
        "Asset",
        "Amount",
        "BalanceBefore",
        "BalanceAfter",
        "AvailableBalance",
        "BookedBalance",
        "ValueDate",
        "BookingDate",
        "TransactionTimestamp",
        "EventTimestamp",
        "ReceivedTimestamp",
        "SourceAuthorityLevel",
        "EvidenceType",
        "EvidenceReference",
        "ReconciliationState",
        "ConfirmationState",
        "SettlementState",
        "FinalityState",
        "ConfidenceScore",
        "RawPayloadReference",
        "PayloadHash",
        "Signature",
        "AuditId",
    ):
        assert f in d, f
    assert d["Amount"] == "100.0000"


def test_unregistered_mt910_is_a_korenet_claim_not_bank_evidence():
    """The estate's loopback-posted MT910s: payload claims credit, provenance is KoreNet."""
    e = ev(
        E.MT910_CREDIT_CONFIRMATION,
        T.CREDITED,
        source="127.0.0.1-ici-webhook",
        amount="7777777.77",
        currency="ZAR",
    )
    assert e.authority is A.INSTRUCTION_SUBMITTED
    assert e.claimed_authority_level == A.DESTINATION_CREDIT_EVIDENCE
    assert (
        "UNREGISTERED_SOURCE" in e.authority_basis and "DOWNGRADED" in e.authority_basis
    )
    d = lt.decide([e])
    assert d.authoritative_state != "CREDITED"
    assert not lt.may_display("CREDITED", d)
    assert d.awaiting_authoritative_evidence and lt.PENDING_EXTERNAL in d.display_state


def test_source_for_wrong_institution_is_capped():
    e = ev(
        E.CAMT053_STATEMENT,
        T.ENTRY_POSTED,
        source="wi-sbza",
        inst="CHASUS33",
        amount="1",
    )
    assert e.authority is A.INSTRUCTION_SUBMITTED


def test_unapproved_and_expired_registrations_are_capped():
    r = _reg(
        _src("x", "B", ll.ChannelClass.SWIFT_FIN, approved=False),
        _src("y", "B", ll.ChannelClass.SWIFT_FIN, until="2000-01-01T00:00:00+00:00"),
    )
    assert (
        ev(E.MT940_STATEMENT, T.ENTRY_POSTED, source="x", inst="B", reg=r).authority
        is A.BANK_AGENT_ACK
    )
    assert (
        ev(E.MT940_STATEMENT, T.ENTRY_POSTED, source="y", inst="B", reg=r).authority
        is A.INSTRUCTION_SUBMITTED
    )


def test_evidence_ceiling_bounds_registered_source():
    e = ev(E.PACS002_STATUS, T.CREDITED, source="wi-sbza", inst="SBZAZAJJ")
    assert (
        e.authority is A.CLEARING_SETTLEMENT_CONFIRMATION
    )  # pacs.002 can never prove a beneficiary credit


def test_reconciliation_result_cannot_be_ingested():
    with pytest.raises(ValueError):
        ev(E.RECONCILIATION_RESULT, T.RECONCILED)


def test_shipped_registry_caps_unregistered_sources():
    # The shipped registry registers credentialed channels only; anything
    # else is still capped at INSTRUCTION_SUBMITTED.
    reg = ll.SourceRegistry.load(
        os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "..",
            "config",
            "omegafinal",
            "ledger-live-sources.v1.yaml",
        )
    )
    assert reg.summary()["registeredSources"] > 0
    assert (
        ev(E.CAMT054_NOTIFICATION, T.CREDITED, source="anyone", reg=reg).authority
        is A.INSTRUCTION_SUBMITTED
    )
    # A registered source may not assert authority for another institution.
    assert (
        ev(
            E.CAMT054_NOTIFICATION,
            T.CREDITED,
            source="fnb-ledger-sync-worker-lick",
            inst="ABSA",
            reg=reg,
        ).authority
        is A.INSTRUCTION_SUBMITTED
    )


# --------------------------------------------------------------- truth


def _successful_chain():
    return [
        ev(E.INSTRUCTION_RECORD, T.SUBMITTED, amount="1000", currency="USD"),
        ev(E.PACS002_STATUS, T.ACCEPTED, source="wi-rtgs", inst="SAMOS"),
        ev(
            E.CAMT054_NOTIFICATION,
            T.ENTRY_POSTED,
            source="wi-sbza",
            inst="SBZAZAJJ",
            amount="1000",
            currency="USD",
            debit_credit_indicator="D",
        ),
        ev(E.CLEARING_CONFIRMATION, T.SETTLED, source="wi-rtgs", inst="SAMOS"),
        ev(
            E.DESTINATION_CREDIT,
            T.CREDITED,
            source="wi-jpm",
            inst="CHASUS33",
            amount="1000",
            currency="USD",
            debit_credit_indicator="C",
        ),
    ]


def test_successful_payment_is_provisional_until_reconciled():
    d = lt.decide(_successful_chain())
    assert d.authoritative_state == "CREDITED" and d.current_state == "CREDITED"
    assert d.finality_state is lt.FinalityState.PROVISIONAL
    assert not lt.finality_permitted(d)
    assert d.outstanding_evidence[0]["state"] == "AVAILABLE"


def test_final_requires_bank_authoritative_reconciliation():
    chain = _successful_chain()
    exp = lr.ReconItem(
        "exp-1",
        lr.ItemType.PAYMENT,
        Decimal("1000"),
        "USD",
        direction="D",
        keys={"uetr": UETR},
    )
    act = lr.ReconItem.from_ledger_event(chain[2])
    run = lr.ReconciliationEngine().run([exp], [act])
    minted = lr.reconciled_events(run, {"exp-1": exp}, {act.item_id: act}, REG)
    assert len(minted) == 1 and minted[0].authority is A.RECONCILED_FINAL
    d = lt.decide(chain + minted)
    assert d.current_state == "FINAL" and lt.finality_permitted(d)


def test_reconciliation_against_korenet_evidence_never_mints_final():
    internal = ev(
        E.MT910_CREDIT_CONFIRMATION,
        T.CREDITED,
        source="ici",
        amount="1000",
        currency="USD",
    )
    exp = lr.ReconItem(
        "exp-1",
        lr.ItemType.PAYMENT,
        Decimal("1000"),
        "USD",
        direction="D",
        keys={"uetr": UETR},
    )
    act = lr.ReconItem.from_ledger_event(internal)
    run = lr.ReconciliationEngine().run([exp], [act])
    assert run.matched  # amounts and keys agree...
    assert (
        lr.reconciled_events(run, {"exp-1": exp}, {act.item_id: act}, REG) == []
    )  # ...but no level-9 truth


@pytest.mark.parametrize("include_posting", [False, True])
def test_reconciliation_without_destination_credit_is_not_final(include_posting):
    chain = _successful_chain()
    expected = lr.ReconItem(
        "exp-1",
        lr.ItemType.PAYMENT,
        Decimal("1000"),
        "USD",
        direction="D",
        keys={"uetr": UETR},
    )
    actual = lr.ReconItem.from_ledger_event(chain[2])
    run = lr.ReconciliationEngine().run([expected], [actual])
    reconciled = lr.reconciled_events(
        run, {"exp-1": expected}, {actual.item_id: actual}, REG
    )
    decision = lt.decide((chain[:4] if include_posting else []) + reconciled)
    assert decision.current_state != "FINAL"
    assert decision.finality_state is not lt.FinalityState.FINAL
    assert not lt.finality_permitted(decision)
    assert not lt.may_display("CREDITED", decision)
    assert not lt.may_display("AVAILABLE", decision)
    assert not lt.may_display("FINAL", decision)


def test_rejected_payment():
    d = lt.decide(
        [
            ev(E.INSTRUCTION_RECORD, T.SUBMITTED),
            ev(E.PACS002_STATUS, T.REJECTED, source="wi-rtgs", inst="SAMOS"),
        ]
    )
    assert d.current_state == "REJECTED" and d.outstanding_evidence == []


def test_delayed_posting_awaits_without_fabricating():
    unregistered = lt.decide(
        [ev(E.INSTRUCTION_RECORD, T.SUBMITTED), ev(E.CONNECTOR_ACK, T.ACCEPTED)]
    )
    assert (
        unregistered.authoritative_state == "SUBMITTED"
    )  # unregistered ack cannot prove acceptance
    d = lt.decide(
        [
            ev(E.INSTRUCTION_RECORD, T.SUBMITTED),
            ev(E.CONNECTOR_ACK, T.ACCEPTED, source="wi-conn", inst="SBZAZAJJ"),
        ]
    )
    assert d.authoritative_state == "ACCEPTED"
    assert d.awaiting_authoritative_evidence
    assert d.recommended_action == "REQUEST_EVIDENCE:GET_LEDGER_ENTRY"


def test_statement_only_confirmation_posts_but_does_not_settle():
    d = lt.decide(
        [
            ev(
                E.MT940_STATEMENT,
                T.ENTRY_POSTED,
                source="wi-sbza",
                inst="SBZAZAJJ",
                amount="5",
                currency="ZAR",
            )
        ]
    )
    assert d.authoritative_state == "POSTED"
    assert not lt.may_display("SETTLED", d)


def test_conflicting_evidence_requires_investigation():
    d = lt.decide(
        [
            ev(
                E.CAMT054_NOTIFICATION,
                T.ENTRY_POSTED,
                source="wi-sbza",
                inst="SBZAZAJJ",
                amount="1000",
                currency="USD",
                debit_credit_indicator="D",
            ),
            ev(
                E.MT940_STATEMENT,
                T.ENTRY_POSTED,
                source="wi-sbza",
                inst="SBZAZAJJ",
                amount="999",
                currency="USD",
                debit_credit_indicator="D",
                external_reference="x",
            ),
        ]
    )
    assert (
        d.current_state == "INVESTIGATION_REQUIRED"
        and d.finality_state is lt.FinalityState.CONFLICTED
    )
    assert (
        d.conflicts[0].kind == "AMOUNT_MISMATCH"
        and d.recommended_action == "OPEN_INVESTIGATION"
    )


def test_bank_rejection_vs_bank_posting_is_contradiction():
    d = lt.decide(
        [
            ev(E.PACS002_STATUS, T.REJECTED, source="wi-rtgs", inst="SAMOS"),
            ev(
                E.CAMT054_NOTIFICATION,
                T.ENTRY_POSTED,
                source="wi-sbza",
                inst="SBZAZAJJ",
                amount="1",
                currency="USD",
            ),
        ]
    )
    assert any(c.kind == "STATUS_CONTRADICTION" for c in d.conflicts)


def test_return_after_credit_is_reversed_finality():
    chain = _successful_chain() + [
        ev(
            E.CAMT054_NOTIFICATION,
            T.RETURNED,
            source="wi-sbza",
            inst="SBZAZAJJ",
            amount="1000",
            currency="USD",
            debit_credit_indicator="C",
            external_reference="ret",
        )
    ]
    d = lt.decide(chain)
    assert (
        d.current_state == "RETURNED" and d.finality_state is lt.FinalityState.REVERSED
    )


def test_destination_credit_confirmation():
    d = lt.decide(
        [
            ev(
                E.DESTINATION_CREDIT,
                T.CREDITED,
                source="wi-jpm",
                inst="CHASUS33",
                amount="1",
                currency="USD",
            )
        ]
    )
    assert d.authoritative_state == "CREDITED" and lt.may_display("CREDITED", d)


def test_no_evidence_is_awaiting():
    d = lt.decide([])
    assert d.current_state == lt.AWAITING and d.authoritative_state == "UNKNOWN"


# --------------------------------------------------------------- normalisers


MT940 = """:20:STMT20261005
:25:SBZAZAJJ/10277185279
:28C:00123/001
:60F:C261004ZAR1000000,00
:61:2610051005D250000,00NTRFREF-OUT-1//BR-778
/UETR/3f2a1b4c-5d6e-4f70-8a91-b2c3d4e5f607
:86:PAYMENT TO CHASUS33
:61:2610051005RC1000,00NTRFREF-RVS//BR-779
:62F:C261005ZAR751000,00
:64:C261005ZAR751000,00
"""


def test_mt940_parse_and_normalise():
    evs = ll.from_swift_statement(
        MT940, "940", source_id="wi-sbza", registry=REG, institution_id="SBZAZAJJ"
    )
    assert [e.event_type for e in evs] == [
        "ENTRY_POSTED",
        "REVERSED",
        "BALANCE_REPORTED",
    ]
    out, rvs, bal = evs
    assert (
        out.uetr == UETR
        and out.amount == "250000.0000"
        and out.debit_credit_indicator == "D"
    )
    assert out.authority is A.BANK_AUTHORITATIVE_LEDGER_EVENT
    assert bal.booked_balance == "751000.0000" and bal.balance_before == "1000000.0000"


def test_mt949_is_rejected_not_guessed():
    with pytest.raises(ValueError):
        ll.parse_swift_statement(MT940, "949")


def test_pacs002_and_camt_mapping():
    p = ll.from_pacs002(
        {"TxSts": "ACSC", "UETR": UETR, "MsgId": "m1"},
        source_id="wi-rtgs",
        registry=REG,
        institution_id="SAMOS",
    )
    assert (
        p.event_type == "SETTLED" and p.authority is A.CLEARING_SETTLEMENT_CONFIRMATION
    )
    c = ll.from_camt_entry(
        {"Amt": "10", "Ccy": "EUR", "CdtDbtInd": "CRDT", "Sts": "PDNG", "UETR": UETR},
        message="camt.054",
        source_id="wi-sbza",
        registry=REG,
        institution_id="SBZAZAJJ",
    )
    assert (
        c.event_type == "SUBMITTED"
        and c.authority is A.BANK_LEDGER_OBSERVATION
        and c.debit_credit_indicator == "C"
    )


# --------------------------------------------------------------- store / idempotency / replay


def test_duplicate_message_and_replay_are_idempotent():
    s = ll.LedgerEventStore()
    e = ev(
        E.MT940_STATEMENT,
        T.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        amount="1",
        currency="ZAR",
        evidence_reference="r1",
    )
    replay = ev(
        E.MT940_STATEMENT,
        T.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        amount="1",
        currency="ZAR",
        evidence_reference="r1",
    )
    assert e.ledger_event_id == replay.ledger_event_id
    assert s.ingest(e).accepted and s.ingest(replay).duplicate and len(s) == 1


def test_corrected_resubmission_is_a_conflict_not_an_override():
    s = ll.LedgerEventStore()
    v1 = ev(
        E.MT940_STATEMENT,
        T.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        amount="1",
        currency="ZAR",
        evidence_reference="STMT-V",
    )
    v2 = ev(
        E.MT940_STATEMENT,
        T.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        amount="2",
        currency="ZAR",
        evidence_reference="STMT-V",
    )
    s.ingest(v1)
    r = s.ingest(v2)
    assert r.accepted and r.supersession_conflict == v1.ledger_event_id


def test_balance_delta_detection():
    s = ll.LedgerEventStore()
    b1 = ll.from_balance_poll(
        {"accountId": "N1", "currency": "USD", "booked": "100", "asOf": "t1"},
        source_id="wi-jpm",
        registry=REG,
        institution_id="CHASUS33",
    )
    b2 = ll.from_balance_poll(
        {"accountId": "N1", "currency": "USD", "booked": "75", "asOf": "t2"},
        source_id="wi-jpm",
        registry=REG,
        institution_id="CHASUS33",
    )
    assert s.ingest(b1).balance_delta is None
    assert s.ingest(b2).balance_delta["delta"] == "-25.0000"


def test_outbox_is_idempotent_and_catalogued():
    o = LedgerOutbox()
    assert o.enqueue("ledger.nostro.break", {}, idempotency_key="k", correlation_id="c")
    assert (
        o.enqueue("ledger.nostro.break", {}, idempotency_key="k", correlation_id="c")
        is None
    )
    with pytest.raises(ValueError):
        o.enqueue("ledger.made.up", {}, idempotency_key="k", correlation_id=None)
    assert len(LEDGER_LIVE_EVENTS) == 23
    assert (
        o.flush()["delivered"] == 0
    )  # no transport configured → never claims delivery


# --------------------------------------------------------------- reconciliation


def _i(iid, amt, ccy="USD", **kw):
    return lr.ReconItem(
        iid, kw.pop("item_type", lr.ItemType.PAYMENT), Decimal(amt), ccy, **kw
    )


def test_exact_split_partial_fee_fx_timing():
    eng = lr.ReconciliationEngine()
    run = eng.run(
        [
            _i("e1", "100", keys={"uetr": "u1"}),
            _i("e2", "100", keys={"uetr": "u2"}),
            _i("e3", "100", keys={"uetr": "u3"}),
            _i("e4", "1000", keys={"uetr": "u4"}),
            _i("e5", "100", keys={"uetr": "u5"}),
            _i("e6", "100", keys={"uetr": "u6"}, value_date="2026-10-01"),
        ],
        [
            _i("a1", "100", keys={"uetr": "u1"}),
            _i("a2a", "60", keys={"uetr": "u2"}),
            _i("a2b", "40", keys={"uetr": "u2"}),
            _i("a3", "70", keys={"uetr": "u3"}),
            _i("a4", "995", keys={"uetr": "u4"}),
            _i("a5", "1850", "ZAR", keys={"uetr": "u5"}, fx_rate=Decimal("18.5")),
            _i("a6", "100", keys={"uetr": "u6"}, value_date="2026-10-02"),
        ],
    )
    by = {r.expected_ids[0]: r.outcome for r in run.results if r.expected_ids}
    assert by == {
        "e1": lr.MatchOutcome.EXACT,
        "e2": lr.MatchOutcome.SPLIT_SETTLEMENT,
        "e3": lr.MatchOutcome.PARTIAL_SETTLEMENT,
        "e4": lr.MatchOutcome.FEE_DIFFERENCE,
        "e5": lr.MatchOutcome.FX_DIFFERENCE,
        "e6": lr.MatchOutcome.TIMING_DIFFERENCE,
    }


def test_aggregated_settlement():
    run = lr.ReconciliationEngine().run(
        [
            _i("e1", "40", keys={"payment_id": "p1"}),
            _i("e2", "60", keys={"payment_id": "p2"}),
        ],
        [_i("batch", "100", aggregates=["p1", "p2"])],
    )
    assert run.results[0].outcome is lr.MatchOutcome.AGGREGATED_SETTLEMENT


def test_reversal_and_return_net_out():
    run = lr.ReconciliationEngine().run(
        [_i("e1", "100", keys={"uetr": "u1"})],
        [
            _i("a1", "100", keys={"uetr": "u1"}),
            _i("r1", "100", keys={"uetr": "u1"}, kind=lr.ItemKind.RETURN),
        ],
    )
    assert run.results[0].outcome is lr.MatchOutcome.RETURNED and run.exceptions


def test_probabilistic_is_only_proposed_and_never_amount_only():
    eng = lr.ReconciliationEngine()
    run = eng.run(
        [
            _i(
                "e1",
                "100",
                counterparty="ACME",
                reference="INV-2026-77",
                value_date="2026-10-01",
            )
        ],
        [
            _i(
                "a1",
                "100",
                counterparty="ACME",
                reference="INV2026-77",
                value_date="2026-10-01",
            )
        ],
    )
    assert run.results[0].outcome is lr.MatchOutcome.PROPOSED_MATCH and not run.matched
    amount_only = eng.run([_i("e1", "100")], [_i("a1", "100")])
    assert {r.outcome for r in amount_only.results} == {
        lr.MatchOutcome.UNMATCHED_EXPECTED,
        lr.MatchOutcome.UNMATCHED_ACTUAL,
    }


def test_manual_match_requires_actor_and_reason():
    eng = lr.ReconciliationEngine()
    assert not eng.run(
        [_i("e1", "1")], [_i("a1", "1")], [{"expectedIds": ["e1"], "actualIds": ["a1"]}]
    ).matched
    run = eng.run(
        [_i("e1", "1")],
        [_i("a1", "1")],
        [
            {
                "expectedIds": ["e1"],
                "actualIds": ["a1"],
                "actor": "ops@k",
                "reason": "confirmed by bank email ref 9",
            }
        ],
    )
    assert run.matched[0].outcome is lr.MatchOutcome.MANUAL_MATCH


# --------------------------------------------------------------- nostro


def test_nostro_balanced_break_and_unobserved():
    exp = nostro.position_from_entries(
        "N1",
        "usd",
        "KORENET_EXPECTED",
        "1000",
        [{"amount": "200", "dc": "D"}, {"amount": "50", "dc": "C"}],
    )
    rep = nostro.position_from_entries(
        "N1", "USD", "BANK_REPORTED", "1000", [], closing="850", authority_level=6
    )
    assert nostro.reconcile_position(exp, rep)["state"] == "BALANCED"
    bad = nostro.position_from_entries(
        "N1", "USD", "BANK_REPORTED", "1000", [], closing="800", authority_level=6
    )
    r = nostro.reconcile_position(exp, bad, "10")
    assert r["state"] == "NOSTRO_BREAK" and r["difference"] == "-50"
    assert nostro.reconcile_position(exp, None)["state"] == "NOSTRO_UNOBSERVED"
    weak = nostro.position_from_entries(
        "N1", "USD", "BANK_REPORTED", "1000", [], closing="850", authority_level=1
    )
    assert nostro.reconcile_position(exp, weak)["state"] == "PROVISIONALLY_BALANCED"


def test_nostro_pending_entries_are_not_booked():
    p = nostro.position_from_entries(
        "N1",
        "USD",
        "BANK_REPORTED",
        "0",
        [{"amount": "5", "dc": "C", "status": "PENDING"}],
    )
    assert p.pending_entries == 1 and p.credits == 0


# --------------------------------------------------------------- HTTP surface


@pytest.fixture()
def client(monkeypatch):
    from types import SimpleNamespace

    from fastapi.testclient import TestClient
    from pcf import app as app_mod
    from pcf import ledger_api

    monkeypatch.setattr(ledger_api, "STORE", ll.LedgerEventStore())
    monkeypatch.setattr(ledger_api, "OUTBOX", LedgerOutbox())
    from pcf.durable_outbox import DurableBalanceObservations
    from test_durable_outbox import Store

    balance_stores = {}

    def observe(event):
        store = balance_stores.setdefault(
            event.tenant_id, Store(tenant=event.tenant_id)
        )
        return DurableBalanceObservations(lambda: store).observe(event)

    monkeypatch.setattr(
        ledger_api, "BALANCE_OBSERVATIONS", SimpleNamespace(observe=observe)
    )

    def accept(events, *, work=None):
        result = ledger_api._process_ingest(events)
        return True, (
            ledger_api._complete_reconciliation(work, result)
            if work is not None
            else result
        )

    monkeypatch.setattr(
        ledger_api,
        "INBOX",
        SimpleNamespace(
            tenant_id="synthetic-test-tenant",
            accept=accept,
            assert_durable_ready=lambda: None,
            start=lambda: None,
            stop=lambda: None,
            stats=lambda: {"persistence": "MEMORY_TEST", "byStatus": {}},
        ),
    )
    for name in ("assert_durable_ready", "start", "stop"):
        monkeypatch.setattr(ledger_api.OUTBOX, name, lambda: None, raising=False)
    monkeypatch.setattr(ledger_api, "REGISTRY", REG)
    monkeypatch.setattr(ledger_api, "_DECISIONS", {})
    monkeypatch.setattr(app_mod.watch, "start", lambda: None)
    app_mod._reset_sql_probes()

    class StateProbeConnection:
        def rollback(self):
            return None

        def close(self):
            return None

    state_probe_connection = StateProbeConnection()
    state_store = SimpleNamespace(
        connect=lambda: state_probe_connection,
        check_ready=lambda connection: None,
    )
    monkeypatch.setattr(
        app_mod.OPERATIONAL_STATE,
        "store",
        lambda: state_store,
    )
    registry = app_mod.dataestate.ProductionDataAuthorityRegistry(
        [
            app_mod.dataestate.DataAuthorityEntry(
                "test-domain", "OPERATIONAL", "SQL:test", "SQL:test", False
            )
        ],
        "test-config",
    )
    monkeypatch.setattr(
        app_mod.dataestate.ProductionDataAuthorityRegistry, "load", lambda: registry
    )
    return TestClient(app_mod.app), ledger_api, app_mod


def test_ingest_fails_closed_without_verified_principal(client):
    c, _, _ = client
    r = c.post("/ledger/events", json={"kind": "balance", "payload": {}})
    assert r.status_code in (401, 503)


def test_duplicate_persistence_failure_is_sanitized_and_audited_at_the_http_boundary(
    client, monkeypatch
):
    from fastapi import HTTPException

    _, api, _ = client
    reported = []
    original = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        correlation_id="original-correlation",
    )

    def failed_reader(**keys):
        raise RuntimeError("private connection details")

    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: False, reader=failed_reader),
    )
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: reported.append((code, correlation_id)),
    )
    with pytest.raises(HTTPException) as failure:
        api._process_ingest([original])
    assert failure.value.status_code == 503
    assert "private connection" not in str(failure.value.detail)
    assert failure.value.detail["correlationId"] == "original-correlation"
    assert reported == [("PCF_LEDGER_INGEST_FAILED", "original-correlation")]


def test_decision_cache_advances_only_after_all_notifications_are_enqueued(
    client, monkeypatch
):
    _, api, _ = client
    event = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
    )
    subject = "uetr:" + UETR
    decision = lt.decide([event], {"key": subject})
    enqueue = api.OUTBOX.enqueue
    calls = []

    def fail_second(*args, **kwargs):
        calls.append(args[0])
        if len(calls) == 2:
            raise RuntimeError("synthetic outbox outage")
        return enqueue(*args, **kwargs)

    monkeypatch.setattr(api.OUTBOX, "enqueue", fail_second)
    with pytest.raises(RuntimeError, match="synthetic outbox outage"):
        api._publish_decision(subject, decision, [], events=[event])
    assert subject not in api._DECISIONS

    monkeypatch.setattr(api.OUTBOX, "enqueue", enqueue)
    api._publish_decision(subject, decision, [], events=[event])
    assert api._DECISIONS[subject] is decision
    names = [record["eventName"] for record in api.OUTBOX.pending()]
    assert "ledger.authority.changed" in names
    assert "ledger.finality.changed" in names
    assert len(names) == len(set(names))


@pytest.mark.parametrize("recreate_store", [False, True])
def test_ingest_retry_recovers_notifications_from_persisted_duplicate(
    client, monkeypatch, recreate_store
):
    from fastapi import HTTPException

    _, api, _ = client
    persisted, writes, errors = {}, [], []
    event = ev(
        ll.EvidenceType.CAMT053_STATEMENT,
        ll.LedgerEventType.ENTRY_POSTED,
        source="wi-sbza",
        inst="SBZAZAJJ",
        correlation_id="synthetic-retry",
    )

    def write(value):
        if value.ledger_event_id in persisted:
            return False
        persisted[value.ledger_event_id] = value
        writes.append(value.ledger_event_id)
        return True

    def read(**keys):
        return [
            value
            for value in persisted.values()
            if all(
                getattr(value, key) == match
                for key, match in keys.items()
                if match is not None
            )
        ]

    monkeypatch.setattr(api, "STORE", ll.LedgerEventStore(writer=write, reader=read))
    enqueue = api.OUTBOX.enqueue
    monkeypatch.setattr(
        api.OUTBOX, "report_infrastructure_error", lambda *args: errors.append(args)
    )

    def fail_enqueue(*args, **kwargs):
        raise RuntimeError("synthetic private storage details")

    monkeypatch.setattr(api.OUTBOX, "enqueue", fail_enqueue)
    with pytest.raises(HTTPException) as failure:
        api._process_ingest([event])
    assert failure.value.status_code == 503
    assert "synthetic private storage details" not in str(failure.value.detail)
    assert errors == [("PCF_LEDGER_NOTIFICATION_FAILED", "synthetic-retry")]
    assert writes == [event.ledger_event_id]

    if recreate_store:
        monkeypatch.setattr(
            api, "STORE", ll.LedgerEventStore(writer=write, reader=read)
        )
        monkeypatch.setattr(api, "OUTBOX", LedgerOutbox())
        monkeypatch.setattr(api, "_DECISIONS", {})
    else:
        monkeypatch.setattr(api.OUTBOX, "enqueue", enqueue)
    result = api._process_ingest([event])
    assert result["results"][0]["duplicate"] is True
    assert result["decisions"]
    assert writes == [event.ledger_event_id]
    names = [record["eventName"] for record in api.OUTBOX.pending()]
    assert names.count("ledger.entry.detected") == 1
    assert names.count("ledger.transaction.posted") == 1
    assert "ledger.authority.changed" in names


def test_startup_rejects_volatile_storage_before_starting_watch(client, monkeypatch):
    _, api, app_mod = client
    errors = []
    started = []
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(app_mod.watch, "start", lambda: started.append(True))
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    with pytest.raises(RuntimeError, match="dedicated SQL ledger writer"):
        app_mod._start_watch()
    assert not started
    assert errors[0][0] == "PCF_DURABLE_SQL_REQUIRED"
    assert errors[0][1]


def test_startup_requires_evidence_sql_even_with_a_durable_writer(client, monkeypatch):
    _, api, app_mod = client
    errors = []
    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: True, reader=lambda **keys: []),
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: False)
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    with pytest.raises(RuntimeError, match="SQL evidence storage"):
        app_mod._start_watch()
    assert errors[0][0] == "PCF_DURABLE_SQL_REQUIRED"


def test_startup_accepts_configured_sql_and_starts_watch(client, monkeypatch):
    _, api, app_mod = client
    started = []
    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: True, reader=lambda **keys: []),
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(app_mod, "_verify_sql_evidence_store", lambda: None)
    monkeypatch.setattr(app_mod.watch, "start", lambda: started.append(True))
    app_mod._start_watch()
    assert started == [True]


def test_startup_rejects_writer_only_storage_without_sql_recovery(client, monkeypatch):
    _, api, app_mod = client
    errors = []
    monkeypatch.setattr(api, "STORE", ll.LedgerEventStore(writer=lambda event: True))
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    with pytest.raises(RuntimeError, match="SQL evidence storage"):
        app_mod._start_watch()
    assert not api.STORE.durable_reader_configured
    assert errors[0][0] == "PCF_DURABLE_SQL_REQUIRED"


def test_startup_configuration_failure_is_sanitized_and_reported(client, monkeypatch):
    _, api, app_mod = client
    errors = []

    def broken_config():
        raise RuntimeError("private connection value")

    monkeypatch.setattr(app_mod.source_factory, "has_dsn", broken_config)
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    with pytest.raises(
        RuntimeError, match="valid durable SQL configuration"
    ) as failure:
        app_mod._start_watch()
    assert "private connection value" not in str(failure.value)
    assert errors[0][0] == "PCF_DURABLE_SQL_CONFIGURATION_INVALID"


def test_startup_operational_sql_failure_stops_watch_and_is_sanitized(
    client, monkeypatch
):
    _, api, app_mod = client
    errors = []
    started = []
    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: True, reader=lambda **keys: []),
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(app_mod, "_verify_sql_evidence_store", lambda: None)
    monkeypatch.setattr(app_mod.watch, "start", lambda: started.append(True))

    def unavailable():
        raise RuntimeError("private state connection value")

    monkeypatch.setattr(app_mod.OPERATIONAL_STATE, "store", unavailable)
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    with pytest.raises(RuntimeError, match="operational SQL storage") as failure:
        app_mod._start_watch()
    assert "private state connection" not in str(failure.value)
    assert not started
    assert errors[0][0] == "PCF_STATE_STORAGE_UNAVAILABLE"


@pytest.mark.parametrize("operation", ["assert_durable_ready", "start"])
def test_startup_outbox_failure_does_not_start_watch(client, monkeypatch, operation):
    _, api, app_mod = client
    started, errors = [], []
    monkeypatch.setattr(
        api,
        "STORE",
        ll.LedgerEventStore(writer=lambda event: True, reader=lambda **keys: []),
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setattr(app_mod, "_verify_sql_evidence_store", lambda: None)
    monkeypatch.setattr(app_mod.watch, "start", lambda: started.append(True))

    def unavailable():
        raise RuntimeError("synthetic private outbox connection")

    monkeypatch.setattr(api.OUTBOX, operation, unavailable)
    monkeypatch.setattr(
        api.OUTBOX, "report_infrastructure_error", lambda *args: errors.append(args)
    )
    with pytest.raises(RuntimeError, match="verified durable outbox") as failure:
        app_mod._start_watch()
    assert "private outbox connection" not in str(failure.value)
    assert started == []
    assert errors[0][0] == "PCF_OUTBOX_STORAGE_UNAVAILABLE"


def test_readiness_surfaces_estate_storage_blockers_without_conflating_dependency_readiness(
    client, monkeypatch
):
    http, api, app_mod = client
    registry = app_mod.dataestate.ProductionDataAuthorityRegistry(
        [
            app_mod.dataestate.DataAuthorityEntry(
                "CASE_STATE", "OPERATIONAL", "IN_PROCESS:pcf", "SQL:korenet-sql", True
            )
        ],
        "test-config",
    )
    monkeypatch.setattr(
        app_mod.dataestate.ProductionDataAuthorityRegistry, "load", lambda: registry
    )
    monkeypatch.setattr(
        api,
        "health",
        lambda: {
            "store": {"persistence": "MSSQL", "readThrough": True},
            "sources": {"registered": 1},
            "ingestAuth": "VERIFIED_JWT_REQUIRED",
            "outbox": {"transport": "SERVICE_BUS"},
        },
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)

    class Database:
        def cursor(self):
            return self

        def execute(self, statement):
            return self

        def nextset(self):
            return False

        def fetchone(self):
            return (1,)

        def rollback(self):
            return None

        def close(self):
            return None

    monkeypatch.setattr(app_mod.source_factory, "connect", lambda timeout_s: Database())
    response = http.get("/readyz")
    assert response.status_code == 200
    assert not response.json()["checks"]["storageDeclarationsAligned"]
    assert response.json()["storage"]["blockers"][0]["domain"] == "CASE_STATE"
    assert not response.json()["storage"]["runtimeVerified"]
    assert registry.entries[0].current_authority == "IN_PROCESS:pcf"
    assert http.get("/healthz").status_code == 200
    assert http.get("/health/live").status_code == 200
    assert http.get("/health/ready").status_code == 200


def test_readiness_fails_closed_without_production_dependencies(client, monkeypatch):
    http, _, app_mod = client
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: False)
    response = http.get("/readyz")
    assert response.status_code == 503
    assert not response.json()["checks"]["durableLedgerStoreConfigured"]
    assert not response.json()["checks"]["evidenceDatabaseReachable"]
    assert http.get("/health").status_code == 200


@pytest.mark.parametrize(
    "database_available,schema_available",
    [
        (True, True),
        (False, True),
        (True, False),
    ],
)
def test_readiness_checks_sql_and_sanitizes_failure(
    client, monkeypatch, database_available, schema_available
):
    http, api, app_mod = client
    from pcf import mssql_source

    monkeypatch.delenv("PCF_DB_PROVIDER", raising=False)
    statements = []
    errors = []
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    monkeypatch.setattr(
        api,
        "health",
        lambda: {
            "store": {"persistence": "MSSQL", "readThrough": True},
            "sources": {"registered": 1},
            "ingestAuth": "VERIFIED_JWT_REQUIRED",
            "outbox": {"transport": "SERVICE_BUS"},
        },
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    monkeypatch.setenv("PCF_SQL_READYZ_TIMEOUT_S", "2")

    class Cursor:
        def __init__(self):
            self.closed = False

        def execute(self, statement):
            statements.append(statement)
            assert statement in ("SELECT 1", mssql_source.READINESS_BATCH_SQL)
            if statement == "SELECT 1" and not database_available:
                raise RuntimeError("connection contains sensitive credentials")
            if statement == mssql_source.READINESS_BATCH_SQL and not schema_available:
                raise RuntimeError("permission denied on private schema")
            return self

        def nextset(self):
            return False

        def fetchone(self):
            return (1,)

        def close(self):
            self.closed = True
            self.close_calls += 1
            if not cleanup_available and self.close_calls == 2:
                raise RuntimeError("private connection cleanup error")

    class Database:
        def __init__(self):
            self.closed = False
            self.rollbacks = 0
            self.cursors = []

        def cursor(self):
            cursor = Cursor()
            self.cursors.append(cursor)
            return cursor

        def rollback(self):
            self.rollbacks += 1

        def close(self):
            self.closed = True

    database = Database()

    def connect(timeout_s):
        assert timeout_s == 2
        return database

    monkeypatch.setattr(app_mod.source_factory, "connect", connect)
    response = http.get("/readyz")
    ready = database_available and schema_available
    assert response.status_code == (200 if ready else 503)
    assert response.json()["checks"]["evidenceDatabaseReachable"] is database_available
    assert response.json()["checks"]["evidenceSchemaReadable"] is ready
    # Healthy probe connections stay warm; failed probe connections are closed
    # and discarded so the next probe can establish a clean replacement.
    assert database.closed is not ready
    assert "sensitive credentials" not in response.text
    assert "private schema" not in response.text
    expected_statements = ["SELECT 1"]
    if database_available:
        expected_statements.append(mssql_source.READINESS_BATCH_SQL)
    assert statements == expected_statements
    if ready:
        assert database.rollbacks == 1
    assert len(errors) == (0 if ready else 1)
    if errors:
        assert errors[0][0] == "PCF_SQL_READINESS_FAILED"
        assert errors[0][1]


def test_readiness_reuses_warm_evidence_probe_connection(client, monkeypatch):
    http, api, app_mod = client
    monkeypatch.setattr(
        api,
        "health",
        lambda: {
            "store": {"persistence": "MSSQL", "readThrough": True},
            "sources": {"registered": 1},
            "ingestAuth": "VERIFIED_JWT_REQUIRED",
            "outbox": {"transport": "SERVICE_BUS"},
        },
    )
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)
    connections = []

    class Cursor:
        def execute(self, statement):
            return self

        def nextset(self):
            return False

        def fetchone(self):
            return (1,)

        def close(self):
            return None

    class Connection:
        def __init__(self):
            self.rollbacks = 0
            self.closed = False

        def cursor(self):
            return Cursor()

        def rollback(self):
            self.rollbacks += 1

        def close(self):
            self.closed = True

    def connect(timeout_s):
        connection = Connection()
        connections.append(connection)
        return connection

    monkeypatch.setattr(app_mod.source_factory, "connect", connect)
    assert http.get("/readyz").status_code == 200
    assert http.get("/readyz").status_code == 200
    assert len(connections) == 1
    assert connections[0].rollbacks == 2
    assert not connections[0].closed


def test_mssql_schema_batch_is_drained_to_validate_every_statement():
    from pcf import mssql_source

    class Cursor:
        def __init__(self):
            self.statements = []
            self.nextset_calls = 0
            self.closed = False

        def execute(self, statement):
            self.statements.append(statement)
            return self

        def nextset(self):
            self.nextset_calls += 1
            return self.nextset_calls < len(mssql_source.READINESS_SQL)

        def close(self):
            self.closed = True

    class Connection:
        def __init__(self):
            self.cursor_instance = Cursor()

        def cursor(self):
            return self.cursor_instance

    connection = Connection()
    mssql_source.check_read_schema(connection)
    assert connection.cursor_instance.statements == [mssql_source.READINESS_BATCH_SQL]
    assert connection.cursor_instance.nextset_calls == len(mssql_source.READINESS_SQL)
    assert connection.cursor_instance.closed


def test_mssql_durable_writer_connection_retries_transient_login(monkeypatch):
    from pcf import ledger_store_mssql

    calls = []
    connection = object()

    def connect():
        calls.append(True)
        if len(calls) < 2:
            raise RuntimeError("HYT00 login timeout")
        return connection

    monkeypatch.setenv("PCF_SQL_CONNECT_ATTEMPTS", "3")
    monkeypatch.setattr(ledger_store_mssql.time, "sleep", lambda seconds: None)
    assert ledger_store_mssql._connect_with_retry(connect) is connection
    assert len(calls) == 2


def test_mssql_durable_reader_uses_retried_provider_connect(monkeypatch):
    from pcf import ledger_store_mssql, mssql_source, source_factory

    connection = object()
    calls = []

    def connect(timeout_s=15):
        calls.append(timeout_s)
        return connection

    monkeypatch.setenv("PCF_STATE_TENANT_ID", "tenant-1")
    monkeypatch.setattr(mssql_source, "resolve_dsn", lambda: "dsn")
    monkeypatch.setattr(source_factory, "connect", connect)
    reader = ledger_store_mssql.reader_from_env(lambda *args: None)
    assert reader.connect() is connection
    assert calls == [15]


def test_mssql_workload_identity_token_is_cached_until_near_expiry(monkeypatch):
    import time
    from types import SimpleNamespace

    import azure.identity
    from pcf import mssql_source

    calls = []

    class Credential:
        def get_token(self, scope):
            calls.append(scope)
            return SimpleNamespace(token="token-1", expires_on=time.time() + 3600)

    monkeypatch.setattr(mssql_source, "_TOKEN_ATTRS", None)
    monkeypatch.setattr(mssql_source, "_TOKEN_CREDENTIAL", None)
    monkeypatch.setattr(mssql_source, "_TOKEN_EXPIRES_ON", 0.0)
    monkeypatch.setattr(azure.identity, "DefaultAzureCredential", lambda: Credential())

    first = mssql_source._token_attrs()
    second = mssql_source._token_attrs()
    assert first == second
    assert calls == [mssql_source._TOKEN_SCOPE]


def test_infrastructure_error_routing_is_explicit_without_transport(
    monkeypatch, caplog
):
    import json

    outbox = LedgerOutbox()
    monkeypatch.setattr(outbox, "_client", None)
    assert not outbox.report_infrastructure_error(
        "PCF_SQL_READINESS_FAILED", "correlation-1"
    )
    logged = [json.loads(record.message) for record in caplog.records]
    assert logged[0]["correlationId"] == "correlation-1"
    assert logged[0]["error"]["code"] == "PCF_SQL_READINESS_FAILED"
    assert logged[1]["delivery"] == "TRANSPORT_UNAVAILABLE"


def test_readiness_rejects_legacy_provider_configuration(client, monkeypatch):
    http, api, _ = client
    reported = []
    monkeypatch.setenv("PCF_DB_PROVIDER", "postgres")
    monkeypatch.setattr(
        api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation: reported.append(code),
    )
    response = http.get("/readyz")
    assert response.status_code == 503
    assert not response.json()["checks"]["evidenceDatabaseConfigured"]
    assert reported == ["PCF_SQL_CONFIGURATION_INVALID"]


@pytest.mark.parametrize(
    "component,field,value,check",
    [
        ("store", "persistence", "UNKNOWN", "durableLedgerStoreConfigured"),
        ("sources", "registered", 0, "ledgerSourcesRegistered"),
        ("outbox", "transport", "DISABLED_FAIL_CLOSED", "eventTransportConfigured"),
    ],
)
def test_readiness_rejects_each_missing_dependency(
    client, monkeypatch, component, field, value, check
):
    http, api, app_mod = client
    health = {
        "store": {"persistence": "MSSQL"},
        "sources": {"registered": 1},
        "ingestAuth": "VERIFIED_JWT_REQUIRED",
        "outbox": {"transport": "SERVICE_BUS"},
    }
    health[component][field] = value
    monkeypatch.setattr(api, "health", lambda: health)
    monkeypatch.setattr(app_mod.source_factory, "has_dsn", lambda: True)

    def unexpected_connect(**kwargs):
        raise AssertionError("SQL probe must not run with missing prerequisites")

    monkeypatch.setattr(app_mod.source_factory, "connect", unexpected_connect)
    response = http.get("/readyz")
    assert response.status_code == 503
    assert not response.json()["checks"][check]


def test_ingest_truth_and_events_over_http(client):
    c, api, app_mod = client
    app_mod.app.dependency_overrides[api._principal_dep] = lambda: "wi-sbza"
    try:
        r = c.post(
            "/ledger/statements/swift",
            json={"text": MT940, "mtType": "940", "institution_id": "SBZAZAJJ"},
        )
        assert r.status_code == 200, r.text
        assert [x["authority"] for x in r.json()["results"]][:1] == [
            "BANK_AUTHORITATIVE_LEDGER_EVENT"
        ]
        again = c.post(
            "/ledger/statements/swift",
            json={"text": MT940, "mtType": "940", "institution_id": "SBZAZAJJ"},
        )
        assert all(x["duplicate"] for x in again.json()["results"])
        t = c.get("/ledger/truth", params={"uetr": UETR}).json()
        assert t["AuthoritativeState"] == "POSTED"
        assert (
            c.post(
                "/ledger/events",
                json={
                    "kind": "generic",
                    "evidenceType": "RECONCILIATION_RESULT",
                    "eventType": "RECONCILED",
                    "payload": {},
                },
            ).status_code
            == 422
        )
        topics = c.get("/ledger/topics").json()
        names = {rec for rec in topics["outbox"]["byStatus"]}
        assert names == {"PENDING"}
        h = c.get("/health").json()
        assert h["ledgerLive"]["store"]["persistence"] == "MEMORY_ONLY"
    finally:
        app_mod.app.dependency_overrides.clear()


def test_nostro_and_recon_http(client, monkeypatch):
    c, api, app = client
    monkeypatch.setitem(
        app.app.dependency_overrides,
        api._principal_dep,
        lambda: "synthetic-http-source",
    )
    r = c.post(
        "/nostro/positions/reconcile",
        json={
            "expected": {
                "accountId": "N1",
                "currency": "USD",
                "opening": "100",
                "entries": [{"amount": "10", "dc": "D"}],
            },
            "reported": {
                "accountId": "N1",
                "currency": "USD",
                "opening": "100",
                "closing": "80",
                "authorityLevel": 6,
            },
            "materiality": "1",
        },
    )
    assert r.json()["state"] == "NOSTRO_BREAK"
    rr = c.post(
        "/ledger/reconcile",
        json={
            "expected": [
                {"itemId": "e", "amount": "1", "currency": "USD", "uetr": "u"}
            ],
            "actual": [
                {
                    "itemId": "a",
                    "amount": "1",
                    "currency": "USD",
                    "uetr": "u",
                    "authorityLevel": 1,
                }
            ],
        },
    )
    assert rr.json()["matched"] == 1 and rr.json()["reconciledFinalEventsMinted"] == 0

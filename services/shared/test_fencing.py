"""Tests for fencing.py — leader election, fencing tokens, submission journals.

The properties under test are the ones a scaled-up fleet depends on:
only one replica may hold a lease at a time, a stale epoch is fenced, and a
submission journaled before the external leg can be recovered instead of
resubmitted.
"""

from __future__ import annotations

import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fencing  # noqa: E402
from fencing import (  # noqa: E402
    FileLeaseStore,
    FileSubmissionJournal,
    JournalConflictError,
    LeaderElector,
    NotLeaderError,
)


def test_sql_connector_strips_spn_credentials_and_uses_entra_token(monkeypatch):
    import types

    calls = []

    class Connection:
        pass

    def connect(connstr, **kwargs):
        calls.append((connstr, kwargs))
        return Connection()

    class Provider:
        def token_struct(self):
            return b"token-struct"

    fake_pyodbc = types.SimpleNamespace(connect=connect)
    monkeypatch.setitem(sys.modules, "pyodbc", fake_pyodbc)
    monkeypatch.setattr(fencing, "_sql_token_provider", lambda: Provider())

    conn = fencing._pyodbc_connect(
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:fixture,1433;"
        "Database=fixture;Authentication=ActiveDirectoryServicePrincipal;"
        "UID=client-id;PWD=secret",
        timeout=10,
        autocommit=True,
    )

    assert isinstance(conn, Connection)
    connstr, kwargs = calls[0]
    assert "UID=" not in connstr
    assert "PWD=" not in connstr
    assert "Authentication=" not in connstr
    assert "secret" not in connstr
    assert kwargs["attrs_before"] == {fencing._SQL_COPT_SS_ACCESS_TOKEN: b"token-struct"}


def test_sql_connector_keeps_sql_password_auth(monkeypatch):
    import types

    calls = []

    def connect(connstr, **kwargs):
        calls.append((connstr, kwargs))
        return object()

    monkeypatch.setitem(sys.modules, "pyodbc", types.SimpleNamespace(connect=connect))
    fencing._pyodbc_connect(
        "Server=fixture;Database=fixture;Authentication=SqlPassword;UID=u;PWD=p",
        timeout=10,
        autocommit=True,
    )
    connstr, kwargs = calls[0]
    assert "UID=u" in connstr
    assert "PWD=p" in connstr
    assert "attrs_before" not in kwargs


def test_sql_lease_schema_creation_is_lazy(monkeypatch):
    def fail_if_startup_connects(self):
        raise AssertionError("SQL lease store connected during construction")

    monkeypatch.setattr(fencing.SqlLeaseStore, "_ensure_table", fail_if_startup_connects)
    store = fencing.SqlLeaseStore("Server=fixture;Database=fixture;UID=u;PWD=p")
    assert store is not None


# --------------------------------------------------------------------- leases


def test_single_holder_acquires_and_holds(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    lease = store.try_acquire("settlement-signer", "pod-a", ttl_s=30)
    assert lease is not None and lease.epoch == 1 and lease.holder == "pod-a"
    assert lease.is_live()


def test_second_holder_is_refused_while_lease_is_live(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    assert store.try_acquire("settlement-signer", "pod-a", ttl_s=30) is not None
    assert store.try_acquire("settlement-signer", "pod-b", ttl_s=30) is None


def test_takeover_after_expiry_bumps_the_fencing_epoch(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    first = store.try_acquire("settlement-signer", "pod-a", ttl_s=0.05)
    assert first is not None
    time.sleep(0.1)
    second = store.try_acquire("settlement-signer", "pod-b", ttl_s=30)
    assert second is not None
    assert second.holder == "pod-b"
    assert second.epoch == first.epoch + 1


def test_renew_is_fencing_checked(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    stale = store.try_acquire("settlement-signer", "pod-a", ttl_s=0.05)
    assert stale is not None
    time.sleep(0.1)
    fresh = store.try_acquire("settlement-signer", "pod-b", ttl_s=30)
    assert fresh is not None
    # The fenced holder's old epoch must not renew over the new holder.
    assert store.renew(stale, ttl_s=30) is None
    renewed = store.renew(fresh, ttl_s=30)
    assert renewed is not None and renewed.epoch == fresh.epoch


def test_release_is_conditional_on_epoch(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    stale = store.try_acquire("settlement-signer", "pod-a", ttl_s=0.05)
    time.sleep(0.1)
    fresh = store.try_acquire("settlement-signer", "pod-b", ttl_s=30)
    store.release(stale)  # stale release must not delete the new lease
    current = store.current("settlement-signer")
    assert current is not None and current.epoch == fresh.epoch


def test_elector_require_leader_and_fencing_token(tmp_path):
    store = FileLeaseStore(str(tmp_path))
    elector = LeaderElector("convergence", store, holder="pod-a", ttl_s=30)
    with pytest.raises(NotLeaderError):
        elector.require_leader()
    assert elector.acquire_or_renew()
    token = elector.require_leader()
    assert token == elector.fencing_token and token > 0


# ----------------------------------------------------------------- journal


def test_journal_begin_dedupes_on_key(tmp_path):
    journal = FileSubmissionJournal(str(tmp_path))
    first = journal.begin("k1", "hash-a")
    assert first.fresh and first.record.status == fencing.JOURNAL_INTENT
    second = journal.begin("k1", "hash-a")
    assert not second.fresh and second.record.status == fencing.JOURNAL_INTENT


def test_journal_rejects_same_key_different_payload(tmp_path):
    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    with pytest.raises(JournalConflictError):
        journal.begin("k1", "hash-b")


def test_journal_lifecycle_intent_to_confirmed(tmp_path):
    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    submitted = journal.mark_submitted("k1", "0xtxhash")
    assert submitted.status == fencing.JOURNAL_SUBMITTED
    assert submitted.submission_ref == "0xtxhash"
    confirmed = journal.mark_confirmed("k1", {"status": "CONFIRMED_ON_CHAIN"})
    assert confirmed.status == fencing.JOURNAL_CONFIRMED
    # A retry after confirmation replays, never resubmits.
    replay = journal.begin("k1", "hash-a")
    assert not replay.fresh and replay.record.status == fencing.JOURNAL_CONFIRMED


def test_journal_pending_finds_in_flight_work(tmp_path):
    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    journal.begin("k2", "hash-b")
    journal.mark_submitted("k2", "ref-2")
    journal.begin("k3", "hash-c")
    journal.mark_confirmed("k3", {})
    pending = {r.key for r in journal.pending()}
    assert pending == {"k1", "k2"}


# ------------------------------------------------- ambiguous recovery (escrow)


def _receipt(status, block=100):
    class Receipt:
        pass

    r = Receipt()
    r.status = status
    r.blockNumber = block
    return r


class _FakeEth:
    def __init__(self, receipt):
        self._receipt = receipt

    def get_transaction_receipt(self, _tx):
        return self._receipt


class _FakeWeb3:
    def __init__(self, receipt):
        self.eth = _FakeEth(receipt)


def test_ambiguous_submitted_recovers_original_confirmed_tx(tmp_path):
    """SUBMITTED + mined receipt -> replay the original outcome, no resubmit."""
    from escrow_settlement_submitter import _recover_in_flight

    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    journal.mark_submitted("k1", "0xoriginal")
    record = journal.get("k1")
    result = _recover_in_flight(
        _FakeWeb3(_receipt(status=1)), record, journal, "corr-1"
    )
    assert result["idempotentReplay"] is True
    assert result["transactionHash"] == "0xoriginal"
    assert journal.get("k1").status == fencing.JOURNAL_CONFIRMED


def test_ambiguous_submitted_unmined_tx_refuses_resubmit(tmp_path):
    """SUBMITTED + no receipt -> the original execution is undetermined;
    resubmitting now is the double-execution path, so it must refuse."""
    from escrow_settlement_submitter import (
        EscrowSubmissionRefused,
        _recover_in_flight,
    )

    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    journal.mark_submitted("k1", "0xoriginal")
    record = journal.get("k1")
    with pytest.raises(EscrowSubmissionRefused, match="not yet mined"):
        _recover_in_flight(_FakeWeb3(None), record, journal, "corr-1")


def test_ambiguous_submitted_reverted_tx_marks_failed(tmp_path):
    from escrow_settlement_submitter import (
        EscrowSubmissionRefused,
        _recover_in_flight,
    )

    journal = FileSubmissionJournal(str(tmp_path))
    journal.begin("k1", "hash-a")
    journal.mark_submitted("k1", "0xoriginal")
    record = journal.get("k1")
    with pytest.raises(EscrowSubmissionRefused, match="reverted"):
        _recover_in_flight(_FakeWeb3(_receipt(status=0)), record, journal, "corr-1")
    assert journal.get("k1").status == fencing.JOURNAL_FAILED


def test_ambiguous_submitted_without_ref_needs_manual_recon(tmp_path):
    from escrow_settlement_submitter import (
        EscrowSubmissionRefused,
        _recover_in_flight,
    )

    journal = FileSubmissionJournal(str(tmp_path))
    begun = journal.begin("k1", "hash-a")
    begun.record.status = fencing.JOURNAL_SUBMITTED  # corrupt: no tx ref
    journal._save(begun.record)
    with pytest.raises(EscrowSubmissionRefused, match="manual reconciliation"):
        _recover_in_flight(_FakeWeb3(None), journal.get("k1"), journal, "corr-1")

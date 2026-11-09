from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from pcf.opsmessaging import BankOperationsMessagingGateway
from pcf.state_mssql import MssqlCaseRegister, MssqlOpsCaseRegister, MssqlStateStore, OperationalState, StateConflict, encode
from test_state_mssql import CaseStore, Connection, isolated_sql_dsn, real_state_store


PAYMENT = {"kore_id": "original-kore-id", "uetr": "original-uetr", "correlation_id": "original-correlation"}


def gateway(store, sender=None):
    return BankOperationsMessagingGateway(sender, case_register=MssqlOpsCaseRegister(store))


def send(ops):
    return ops.send("GL_POSTING_EXCEPTION", bank="original-bank", problem_key="original-problem",
                    payload={}, payment=PAYMENT)


def test_restart_preserves_case_reply_sla_and_closure_history():
    store = CaseStore()
    ops = gateway(store, lambda message: {"delivered_at": "2026-10-12T00:00:00Z"})
    message, case = send(ops)
    ops.receive_reply(case.case_id, "ACKNOWLEDGED", at="2026-10-12T00:01:00Z", detail="received")
    assert ops.receive_reply(case.case_id, "RESOLVED", at="2026-10-12T00:02:00Z", detail="bank assertion") == "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"
    expected = ops.case(case.case_id).as_dict()
    restarted = gateway(store)
    assert restarted.case(case.case_id).as_dict() == expected
    assert send(restarted)[1].case_id == message.case_id
    assert restarted.case(case.case_id).sla_marks["gatewayToBank"] == "2026-10-12T00:00:00Z"
    assert restarted.digest()["pendingVerification"] == [case.case_id]
    assert restarted.verify_case_closure(case.case_id, verified=True, actor="original-reviewer")
    closed = restarted.case(case.case_id).as_dict()
    new_case = send(gateway(store))[1]
    assert new_case.case_id != case.case_id
    assert gateway(store).case(case.case_id).as_dict() == closed
    assert [item.case_id for item in gateway(store).open_cases()] == [new_case.case_id]
    assert len(gateway(store).digest()["cases"]) == 2
    assert all(row[0] == "CASE_STATE" and row[1].startswith("OPS_CASE:") for row in store.history)
    assert all(row[4] == "original-correlation" for row in store.history)


@pytest.mark.parametrize("verified", [True, False])
@pytest.mark.parametrize("reply", ["ACKNOWLEDGED", "RESOLVED"])
def test_closed_case_survives_restart_late_reply_and_repeated_closure(verified, reply):
    store = CaseStore()
    ops = gateway(store)
    case_id = send(ops)[1].case_id
    ops.verify_case_closure(case_id, verified=verified, actor="original-reviewer")
    closed = ops.case(case_id).as_dict()
    restarted = gateway(store)
    assert restarted.receive_reply(case_id, reply, at="late") == closed["state"]
    assert restarted.verify_case_closure(case_id, verified=not verified, actor="late-reviewer") is False
    assert restarted.case(case_id).state == closed["state"]
    assert restarted.case(case_id).sla_marks["closedBy"] == "original-reviewer"
    assert restarted.case(case_id).replies[-1]["state"] == reply
    assert restarted.open_cases() == []


@pytest.mark.parametrize("mutation", ["reply", "sla", "close"])
def test_stale_updates_do_not_mutate_losing_snapshot(mutation):
    store = CaseStore()
    ops = gateway(store)
    case_id = send(ops)[1].case_id
    winner, loser = ops.case(case_id), ops.case(case_id)
    before = deepcopy(loser.as_dict())
    winner.record_reply("ACKNOWLEDGED", at="winner")
    with pytest.raises(StateConflict):
        if mutation == "reply":
            loser.record_reply("RESOLVED", at="loser")
        elif mutation == "sla":
            loser.mark_sla("gatewayToBank", "loser")
        else:
            loser.close(verified=True, actor="loser")
    assert loser.as_dict() == before
    assert gateway(store).case(case_id).as_dict() == winner.as_dict()


def test_database_failure_never_sends_or_falls_back_to_memory():
    store = CaseStore()
    delivered = []
    ops = gateway(store, delivered.append)
    case_id = send(ops)[1].case_id
    before = ops.case(case_id).as_dict()
    delivered.clear()
    store.fail = True
    with pytest.raises(RuntimeError, match="reconciliation"):
        ops.receive_reply(case_id, "RESOLVED")
    with pytest.raises(RuntimeError, match="reconciliation"):
        ops.verify_case_closure(case_id, verified=True, actor="reviewer")
    snapshot = ops.case(case_id)
    with pytest.raises(RuntimeError, match="reconciliation"):
        snapshot.mark_sla("gatewayToBank", "failed")
    assert snapshot.as_dict() == before
    new_ops = gateway(store, delivered.append)
    with pytest.raises(RuntimeError, match="reconciliation"):
        new_ops.send("STATUS_REQUEST", bank="bank", problem_key="new-problem", payload={})
    assert delivered == []
    assert new_ops._cases == {} and new_ops._messages == []
    assert ops.case(case_id).as_dict() == before


def test_assurance_and_ops_records_are_distinct():
    store = CaseStore()
    assurance = MssqlCaseRegister(store)
    assurance_case = assurance.open("original-problem")
    ops = gateway(store)
    ops_case = send(ops)[1]
    assert [case.case_id for case in assurance.all()] == [assurance_case.case_id]
    assert assurance.get(ops_case.case_id) is None
    assert ops.case(assurance_case.case_id) is None
    assert assurance.for_payment("original-problem").case_id == assurance_case.case_id
    with pytest.raises(ValueError, match="namespace"):
        assurance.open(next(key for domain, key in store.rows if key.startswith("OPS_CASE:")))


def test_production_factory_has_no_test_mode_memory_fallback(monkeypatch):
    monkeypatch.setenv("PCF_STATE_TEST_MODE", "true")
    state = OperationalState()
    ops = BankOperationsMessagingGateway(case_register=state.ops_cases)
    with pytest.raises(RuntimeError, match="test-mode"):
        send(ops)
    assert state._ops_cases is None and ops._cases == {}


def test_explicit_offline_gateway_remains_available():
    ops = BankOperationsMessagingGateway()
    case_id = send(ops)[1].case_id
    assert ops.receive_reply(case_id, "RESOLVED") == "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"


def test_concurrent_open_recovers_winner_without_second_write():
    seed = CaseStore()
    original = send(gateway(seed))[1]
    stored = deepcopy(seed.rows)

    class ConcurrentStore(CaseStore):
        def save(self, *args, **kwargs):
            self.rows.update(stored)
            raise StateConflict("concurrent winner")

    store = ConcurrentStore()
    assert send(gateway(store))[1].case_id == original.case_id
    assert store.history == []


def test_same_problem_cannot_be_reassigned_to_another_bank():
    store = CaseStore()
    ops = gateway(store)
    send(ops)
    with pytest.raises(StateConflict, match="identity"):
        ops.send("STATUS_REQUEST", bank="different-bank", problem_key="original-problem", payload={}, payment=PAYMENT)


def test_configured_register_cannot_silently_select_offline_memory():
    ops = BankOperationsMessagingGateway(case_register=lambda: None)
    with pytest.raises(RuntimeError, match="unavailable"):
        send(ops)
    assert ops._cases == {}


def test_missing_production_writer_fails_before_case_mutation(monkeypatch):
    for name in ("PCF_STATE_TEST_MODE", "PCF_STATE_SQL_WRITER_CONNECTION_STRING", "PCF_STATE_TENANT_ID"):
        monkeypatch.delenv(name, raising=False)
    ops = BankOperationsMessagingGateway(case_register=OperationalState().ops_cases)
    with pytest.raises(RuntimeError, match="dedicated SQL writer and tenant"):
        send(ops)
    assert ops._cases == {} and ops._messages == []


def test_sql_adapter_reads_are_tenant_bound_and_hash_verified():
    import hashlib

    seed = CaseStore()
    original = send(gateway(seed))[1]
    record_id, (version, payload) = next((key, value) for (domain, key), value in seed.rows.items())
    body = encode(payload)
    connection = Connection(current=(version, body, hashlib.sha256(body.encode()).hexdigest(), body))
    errors = []
    store = MssqlStateStore(lambda: connection, "tenant-original", lambda *error: errors.append(error))
    register = MssqlOpsCaseRegister(store)
    recovered = register.open("original-problem", bank="original-bank", message_type="GL_POSTING_EXCEPTION",
                              destination="PAYMENTS_OPERATIONS", payment=PAYMENT)
    assert recovered.as_dict() == original.as_dict()
    assert connection.statements[0][1] == ("tenant-original", "CASE_STATE", record_id)
    connection.current = (version, body, "corrupt", body)
    with pytest.raises(RuntimeError, match="integrity mismatch"):
        register.open("original-problem", bank="original-bank", message_type="GL_POSTING_EXCEPTION",
                      destination="PAYMENTS_OPERATIONS", payment=PAYMENT)
    assert errors[-1][0] == "PCF_STATE_READ_FAILED"


def test_sql_adapter_history_failure_rolls_back_and_preserves_case_snapshot():
    seed = CaseStore()
    case = send(gateway(seed))[1]
    version, payload = next(iter(seed.rows.values()))
    errors = []
    connection = Connection(current=(version,), fail=True)
    store = MssqlStateStore(lambda: connection, "tenant-original", lambda *error: errors.append(error))
    durable = MssqlOpsCaseRegister(store)._restore(version, payload, -1)
    before = deepcopy(durable.as_dict())
    with pytest.raises(RuntimeError, match="offline injected failure"):
        durable.record_reply("RESOLVED", at="2026-10-12T00:01:00Z")
    assert durable.as_dict() == before == case.as_dict()
    assert connection.rollbacks == 1 and connection.commits == 0
    assert connection.statements[-1][1][:3] == ("tenant-original", "CASE_STATE", MssqlOpsCaseRegister(store)._key("original-problem"))
    assert errors == [("PCF_STATE_WRITE_FAILED", "original-correlation")]


def test_parallel_open_returns_one_case_without_lost_history():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock, local

    barrier, lock, thread_state = Barrier(2), Lock(), local()

    class ParallelStore(CaseStore):
        def load(self, domain, record_id):
            result = super().load(domain, record_id)
            if not getattr(thread_state, "initial_read_complete", False):
                thread_state.initial_read_complete = True
                barrier.wait(timeout=5)
            return result

        def save(self, *args, **kwargs):
            with lock:
                return super().save(*args, **kwargs)

    store = ParallelStore()
    def open_case():
        return MssqlOpsCaseRegister(store).open("original-problem", bank="original-bank",
            message_type="GL_POSTING_EXCEPTION", destination="PAYMENTS_OPERATIONS", payment=PAYMENT)

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(open_case) for _ in range(2)]
        cases = [future.result(timeout=10) for future in futures]
    assert cases[0].as_dict() == cases[1].as_dict()
    assert len(store.rows) == len(store.history) == 1


def test_concurrent_reopen_preserves_terminal_history_and_creates_one_new_cycle():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock, local

    seed = CaseStore()
    ops = gateway(seed)
    case_id = send(ops)[1].case_id
    ops.verify_case_closure(case_id, verified=True, actor="original-reviewer")
    closed = ops.case(case_id).as_dict()
    barrier, lock, thread_state = Barrier(2), Lock(), local()

    class ParallelStore(CaseStore):
        def load(self, domain, record_id):
            result = super().load(domain, record_id)
            if not getattr(thread_state, "initial_read_complete", False):
                thread_state.initial_read_complete = True
                barrier.wait(timeout=5)
            return result

        def save(self, *args, **kwargs):
            with lock:
                return super().save(*args, **kwargs)

    store = ParallelStore()
    store.rows = deepcopy(seed.rows)
    store.history = deepcopy(seed.history)

    def reopen():
        return MssqlOpsCaseRegister(store).open("original-problem", bank="original-bank",
            message_type="GL_POSTING_EXCEPTION", destination="PAYMENTS_OPERATIONS", payment=PAYMENT).as_dict()

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(reopen) for _ in range(2)]
        cases = [future.result(timeout=10) for future in futures]
    assert cases[0] == cases[1]
    assert cases[0]["caseId"] != case_id
    assert len(store.history) == len(seed.history) + 1
    stored_payload = next(iter(store.rows.values()))[1]
    assert stored_payload["cases"][0] == closed
    assert len(stored_payload["cases"]) == 2


@pytest.mark.parametrize("verified", [True, False])
def test_sql_ops_case_restart_closed_replay_and_stale_reply(isolated_sql_dsn, verified):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from uuid import uuid4

    tenant = str(uuid4())
    errors = []
    ops = gateway(real_state_store(isolated_sql_dsn, tenant, errors))
    case_id = send(ops)[1].case_id
    loser = ops.case(case_id)
    closed_event = Event()

    def close_case():
        assert ops.verify_case_closure(case_id, verified=verified, actor="original-reviewer")
        closed_event.set()

    def late_snapshot():
        assert closed_event.wait(timeout=10)
        with pytest.raises(StateConflict):
            loser.record_reply("RESOLVED", at="stale")

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(close_case), workers.submit(late_snapshot)]
        for future in futures:
            future.result(timeout=20)
    closed = ops.case(case_id).as_dict()
    restarted = gateway(real_state_store(isolated_sql_dsn, tenant, errors))
    assert restarted.case(case_id).as_dict() == closed
    reopened = send(restarted)[1]
    assert reopened.case_id != case_id
    assert restarted.case(case_id).as_dict() == closed
    assert restarted.receive_reply(case_id, "RESOLVED", at="late") == closed["state"]
    assert restarted.verify_case_closure(case_id, verified=not verified, actor="late-reviewer") is False
    final = gateway(real_state_store(isolated_sql_dsn, tenant, [])).case(case_id)
    assert final.state == closed["state"]
    assert final.sla_marks["closedAt"] == closed["slaMarks"]["closedAt"]
    assert final.sla_marks["closedBy"] == "original-reviewer"
    assert final.replies == [{"state": "RESOLVED", "at": "late", "detail": ""}]
    assert [case.case_id for case in restarted.open_cases()] == [reopened.case_id]
    assert errors == [("PCF_STATE_WRITE_FAILED", "original-correlation")]


def test_sql_concurrent_reopen_preserves_history_and_tenant_bounds(isolated_sql_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, local
    from uuid import uuid4
    import pyodbc
    from contextlib import closing

    base = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    ops = gateway(base)
    case_id = send(ops)[1].case_id
    ops.receive_reply(case_id, "ACKNOWLEDGED", at="2026-10-12T00:01:00Z")
    ops.verify_case_closure(case_id, verified=True, actor="original-reviewer")
    closed = ops.case(case_id).as_dict()
    barrier, thread_state = Barrier(2), local()

    class ConcurrentSqlStore(MssqlStateStore):
        def load(self, domain, record_id):
            result = super().load(domain, record_id)
            if not getattr(thread_state, "initial_read_complete", False):
                thread_state.initial_read_complete = True
                barrier.wait(timeout=10)
            return result

    store = ConcurrentSqlStore(base.connect, base.tenant_id, base.report_error,
                               expected_database=base.expected_database)

    def reopen():
        return MssqlOpsCaseRegister(store).open("original-problem", bank="original-bank",
            message_type="GL_POSTING_EXCEPTION", destination="PAYMENTS_OPERATIONS", payment=PAYMENT).as_dict()

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(reopen) for _ in range(2)]
        cases = [future.result(timeout=20) for future in futures]
    assert cases[0] == cases[1]
    assert cases[0]["caseId"] != case_id
    restarted = gateway(real_state_store(isolated_sql_dsn, base.tenant_id, []))
    assert restarted.case(case_id).as_dict() == closed
    assert [case.case_id for case in restarted.open_cases()] == [cases[0]["caseId"]]
    other = gateway(real_state_store(isolated_sql_dsn, str(uuid4()), []))
    assert other.case(case_id) is None
    assert other.digest()["cases"] == []
    with closing(pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)) as connection:
        versions = connection.cursor().execute(
            "SELECT Version FROM pcf.StateHistory WHERE TenantId=? ORDER BY Version", base.tenant_id
        ).fetchall()
    assert [row[0] for row in versions] == [1, 2, 3, 4, 5]
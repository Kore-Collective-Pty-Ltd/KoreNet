import hashlib
import json
from contextlib import closing

import pytest
from uuid import uuid4

from pcf.state_recovery import reconcile, rollback
from pcf.state_mssql import StateConflict
from test_state_mssql import isolated_sql_dsn, real_state_store


class Store:
    tenant_id = "tenant-test"

    def record_items(self, domain):
        return [("original", version, payload) for version, payload in self.records(domain)]

    def records(self, domain):
        return [(1, {"paymentKey": "original", "caseId": "original-case", "amount": "1.000000000001"})]

    def connect(self):
        return self

    def cursor(self):
        return self

    def execute(self, query, *parameters):
        assert parameters == ("tenant-test", "CASE_STATE", "original", 1)
        return self

    def fetchone(self):
        payload = json.dumps({"paymentKey": "original", "caseId": "original-case"})
        return payload, hashlib.sha256(payload.encode()).hexdigest()

    def close(self):
        pass

    def save(self, domain, identity, payload, **options):
        assert options == dict(expected_version=3, operation_id="restore-1", correlation_id="correlation-1")
        assert payload["caseId"] == "original-case"
        return 4


def test_reconciliation_preserves_identity_and_precision():
    source = {"original": {"paymentKey": "original", "caseId": "original-case", "amount": "1.000000000001"}}
    assert reconcile(Store(), "CASE_STATE", source)["matched"]
    source["original"]["amount"] = "1.000000000002"
    assert reconcile(Store(), "CASE_STATE", source)["changed"] == ["original"]


def test_rollback_appends_new_version_with_expected_version():
    assert rollback(Store(), "CASE_STATE", "original", 1, expected_version=3,
                    operation_id="restore-1", correlation_id="correlation-1") == 4


def test_rollback_rejects_corrupt_history_before_writing():
    class CorruptStore(Store):
        def fetchone(self):
            return super().fetchone()[0], "0" * 64

        def save(self, *args, **kwargs):
            raise AssertionError("Corrupt rollback must not write a new revision")

    with pytest.raises(StateConflict, match="rollback history integrity"):
        rollback(CorruptStore(), "CASE_STATE", "original", 1, expected_version=3,
                 operation_id="restore-1", correlation_id="correlation-1")


def test_reconciliation_uses_stored_record_ids_not_shared_payment_keys():
    payloads = {
        "OPS_CASE:first": {"paymentKey": "same-payment", "caseId": "first"},
        "OPS_CASE:second": {"paymentKey": "same-payment", "caseId": "second"},
    }

    class KeyedStore(Store):
        def record_items(self, domain):
            return [(identity, 1, payload) for identity, payload in payloads.items()]

        def records(self, domain):
            return [(1, payload) for payload in payloads.values()]

    assert reconcile(KeyedStore(), "CASE_STATE", payloads)["matched"]


def test_sql_reconciliation_preserves_stored_keys_and_tenant_boundary(isolated_sql_dsn):
    store = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    other = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    payloads = {
        "OPS_CASE:first": {"paymentKey": "same-payment", "caseId": "first"},
        "OPS_CASE:second": {"paymentKey": "same-payment", "caseId": "second"},
    }
    for identity, payload in payloads.items():
        store.save("CASE_STATE", identity, payload, expected_version=0,
                   operation_id=identity, correlation_id="recovery-identity-check")
    other.save("CASE_STATE", "OPS_CASE:other-tenant", {"paymentKey": "same-payment"},
               expected_version=0, operation_id="other-tenant", correlation_id="other-tenant")
    assert reconcile(store, "CASE_STATE", payloads)["matched"]
    changed = {**payloads, "OPS_CASE:first": {**payloads["OPS_CASE:first"], "caseId": "changed"}}
    assert reconcile(store, "CASE_STATE", changed)["changed"] == ["OPS_CASE:first"]


def test_sql_rollback_checks_history_and_appends_idempotent_revision(isolated_sql_dsn):
    import pyodbc

    tenant = str(uuid4())
    store = real_state_store(isolated_sql_dsn, tenant, [])
    identity = "original-rollback-record"
    original = {"paymentKey": identity, "caseId": "original-case", "marker": "original"}
    current = {**original, "marker": "current"}
    store.save("CASE_STATE", identity, original, expected_version=0,
               operation_id="original", correlation_id="rollback-test")
    store.save("CASE_STATE", identity, current, expected_version=1,
               operation_id="current", correlation_id="rollback-test")
    with closing(pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)) as connection:
        original_hash = connection.cursor().execute(
            "SELECT PayloadHash FROM pcf.StateHistory WHERE TenantId=? AND Domain=? AND RecordId=? AND Version=?",
            tenant, "CASE_STATE", identity, 1,
        ).fetchone()[0]
        connection.cursor().execute(
            "UPDATE pcf.StateHistory SET PayloadHash=? WHERE TenantId=? AND Domain=? AND RecordId=? AND Version=?",
            "0" * 64, tenant, "CASE_STATE", identity, 1,
        )
        try:
            with pytest.raises(StateConflict, match="rollback history integrity"):
                rollback(store, "CASE_STATE", identity, 1, expected_version=2,
                         operation_id="restore", correlation_id="rollback-test")
            assert store.load("CASE_STATE", identity) == (2, current)
            assert connection.cursor().execute(
                "SELECT COUNT(*) FROM pcf.StateHistory WHERE TenantId=?", tenant,
            ).fetchone()[0] == 2
        finally:
            connection.cursor().execute(
                "UPDATE pcf.StateHistory SET PayloadHash=? WHERE TenantId=? AND Domain=? AND RecordId=? AND Version=?",
                original_hash, tenant, "CASE_STATE", identity, 1,
            )
        assert rollback(store, "CASE_STATE", identity, 1, expected_version=2,
                        operation_id="restore", correlation_id="rollback-test") == 3
        assert rollback(store, "CASE_STATE", identity, 1, expected_version=2,
                        operation_id="restore", correlation_id="rollback-test") == 3
        assert store.load("CASE_STATE", identity) == (3, original)
        with pytest.raises(StateConflict):
            rollback(store, "CASE_STATE", identity, 1, expected_version=2,
                     operation_id="stale-restore", correlation_id="rollback-test")
        other_tenant = real_state_store(isolated_sql_dsn, str(uuid4()), [])
        with pytest.raises(ValueError, match="revision is unavailable"):
            rollback(other_tenant, "CASE_STATE", identity, 1, expected_version=0,
                     operation_id="other-tenant", correlation_id="rollback-test")
        versions = connection.cursor().execute(
            "SELECT Version FROM pcf.StateHistory WHERE TenantId=? ORDER BY Version", tenant,
        ).fetchall()
        assert [row[0] for row in versions] == [1, 2, 3]
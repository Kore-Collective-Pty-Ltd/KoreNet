import json

import pytest

from pcf.state_recovery import reconcile, rollback


class Store:
    tenant_id = "tenant-test"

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
        return (json.dumps({"paymentKey": "original", "caseId": "original-case"}),)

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
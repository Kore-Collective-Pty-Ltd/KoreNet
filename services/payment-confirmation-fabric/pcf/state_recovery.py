"""Explicit PCF state reconciliation and append-only operational rollback."""

from contextlib import closing
import json

from .state_mssql import encode, StateConflict


def reconcile(store, domain, source_records):
    source = {identity: encode(payload) for identity, payload in source_records.items()}
    target = {}
    for version, payload in store.records(domain):
        identity = payload["paymentKey"]
        if identity in target:
            raise StateConflict("Duplicate operational record identity")
        target[identity] = encode(payload)
    return {"domain": domain, "matched": source == target,
            "missing": sorted(set(source) - set(target)),
            "extra": sorted(set(target) - set(source)),
            "changed": sorted(identity for identity in source.keys() & target.keys() if source[identity] != target[identity])}


def rollback(store, domain, record_id, restore_version, *, expected_version, operation_id, correlation_id):
    with closing(store.connect()) as connection:
        row = connection.cursor().execute(
            "SELECT Payload FROM pcf.StateHistory WHERE TenantId=? AND Domain=? AND RecordId=? AND Version=?",
            store.tenant_id, domain, record_id, restore_version,
        ).fetchone()
    if row is None:
        raise ValueError("PCF rollback revision is unavailable")
    return store.save(domain, record_id, json.loads(row[0]), expected_version=expected_version,
                      operation_id=operation_id, correlation_id=correlation_id)
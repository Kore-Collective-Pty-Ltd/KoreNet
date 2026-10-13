import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.sovereign.transaction_blueprint import (
    STAGES,
    TransactionBlueprintVerifier,
    canonical_receipt,
)


NOW = datetime(2026, 10, 13, 12, tzinfo=timezone.utc)


def evidence():
    receipts = []
    predecessor = None
    for index, stage in enumerate(STAGES):
        receipt = {
            "stage": stage,
            "tenantId": "fixture-tenant",
            "transactionId": "fixture-transaction",
            "correlationId": "fixture-correlation",
            "causationId": "fixture-cause",
            "receiptId": f"fixture-{index}",
            "predecessorReceiptId": predecessor,
            "observedAtUtc": NOW.isoformat(),
            "status": "PASS",
            "signature": "fixture-signature",
        }
        receipt["evidenceSha256"] = hashlib.sha256(
            canonical_receipt(receipt)
        ).hexdigest()
        receipts.append(receipt)
        predecessor = receipt["receiptId"]
    return receipts


def verifier(signature=None, audit=None):
    audits, errors, notifications = [], [], []
    engine = TransactionBlueprintVerifier(
        verify_signature=signature or (lambda *args: True),
        emit_audit=audit or audits.append,
        publish_error=lambda topic, event: errors.append((topic, event)),
        notify=notifications.append,
        max_age_seconds=60,
    )
    return engine, audits, errors, notifications


def evaluate(engine, receipts, **overrides):
    scope = dict(
        tenant_id="fixture-tenant",
        transaction_id="fixture-transaction",
        correlation_id="fixture-correlation",
        causation_id="fixture-cause",
        now=NOW,
    )
    scope.update(overrides)
    return engine.evaluate(receipts, **scope)


def test_complete_verified_chain_does_not_authorize_execution():
    engine, audits, errors, notifications = verifier()
    result = evaluate(engine, evidence())
    assert result["status"] == "PASS" and result["evidenceCoverage"] == "COMPLETE"
    assert result["executionAuthorized"] is False
    assert result["auditStatus"] == "ADAPTER_COMPLETED"
    assert len(audits) == 1 and not errors and not notifications


@pytest.mark.parametrize(
    "mutation",
    [
        "scope",
        "causation",
        "hash",
        "stage",
        "lineage",
        "duplicate",
        "failed",
        "future",
        "stale",
        "naive",
    ],
)
def test_invalid_receipt_fails_closed(mutation):
    receipts = evidence()
    record = receipts[1]
    if mutation == "scope":
        record["tenantId"] = "different-tenant"
    elif mutation == "causation":
        record["causationId"] = "unrelated-cause"
    elif mutation == "hash":
        record["evidenceSha256"] = "0" * 64
    elif mutation == "stage":
        record["stage"] = "settle"
    elif mutation == "lineage":
        record["predecessorReceiptId"] = "unrelated"
    elif mutation == "duplicate":
        record["receiptId"] = receipts[0]["receiptId"]
    elif mutation == "failed":
        record["status"] = "FAIL"
    else:
        moment = (
            NOW + timedelta(seconds=1)
            if mutation == "future"
            else NOW - timedelta(seconds=61)
        )
        record["observedAtUtc"] = (
            moment.replace(tzinfo=None).isoformat()
            if mutation == "naive"
            else moment.isoformat()
        )
    if mutation != "hash":
        record["evidenceSha256"] = hashlib.sha256(canonical_receipt(record)).hexdigest()
    engine, audits, errors, notifications = verifier()
    result = evaluate(engine, receipts)
    assert result["status"] == "FAIL" and result["executionAuthorized"] is False
    assert len(audits) == len(errors) == len(notifications) == 1
    assert errors[0][0] == "korenet-infrastructure-errors"
    assert result["findings"][2]["status"] == "FAIL"


@pytest.mark.parametrize("receipts", [[], [None], evidence() + [evidence()[0]]])
def test_missing_malformed_or_extra_receipts_do_not_pass(receipts):
    engine, *_ = verifier()
    assert evaluate(engine, receipts)["status"] == "FAIL"


def test_signature_adapter_must_return_exact_true():
    engine, *_ = verifier(signature=lambda *args: "true")
    assert evaluate(engine, evidence())["status"] == "FAIL"


def test_signed_fresh_receipts_cannot_move_backwards_in_time():
    receipts = evidence()
    receipts[1]["observedAtUtc"] = (NOW - timedelta(seconds=1)).isoformat()
    receipts[1]["evidenceSha256"] = hashlib.sha256(
        canonical_receipt(receipts[1])
    ).hexdigest()
    engine, *_ = verifier()
    result = evaluate(engine, receipts)
    assert result["status"] == "FAIL"
    assert "STAGE_TIME_ORDER_MISMATCH" in result["findings"][1]["reasons"]


def test_signature_adapter_failure_is_sanitized():
    def broken(*args):
        raise RuntimeError("private credential information")

    engine, audits, errors, notifications = verifier(signature=broken)
    result = evaluate(engine, evidence())
    assert result["status"] == "FAIL"
    assert "private credential" not in str((result, audits, errors, notifications))


def test_audit_failure_prevents_success():
    def broken(event):
        raise RuntimeError("audit unavailable")

    engine, _, errors, notifications = verifier(audit=broken)
    result = evaluate(engine, evidence())
    assert result["status"] == "FAIL" and result["auditStatus"] == "FAILED"
    assert len(errors) == len(notifications) == 1


def test_configuration_and_scope_fail_closed():
    with pytest.raises(ValueError):
        TransactionBlueprintVerifier(
            verify_signature=None,
            emit_audit=None,
            publish_error=None,
            notify=None,
            max_age_seconds=60,
        )
    engine, *_ = verifier()
    with pytest.raises(ValueError):
        evaluate(engine, evidence(), tenant_id="")
    with pytest.raises(ValueError):
        evaluate(engine, evidence(), now=NOW.replace(tzinfo=None))
    with pytest.raises(ValueError):
        evaluate(engine, "not-receipts")


def test_eventbus_failure_still_attempts_notification_and_cannot_return_success():
    engine, _, _, notifications = verifier()

    def broken(*args):
        raise RuntimeError("private connection details")

    engine.publish_error = broken
    with pytest.raises(RuntimeError, match="EVENTBUS_DELIVERY_FAILED") as raised:
        evaluate(engine, [])
    assert len(notifications) == 1
    assert "private connection" not in str(raised.value)


def test_notification_failure_does_not_suppress_bus_event():
    engine, _, errors, _ = verifier()

    def broken(event):
        raise RuntimeError("private webhook details")

    engine.notify = broken
    with pytest.raises(RuntimeError, match="NOTIFICATION_DELIVERY_FAILED"):
        evaluate(engine, [])
    assert len(errors) == 1

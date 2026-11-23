import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.sovereign.transaction_blueprint import (
    STAGES,
    LickEvidenceAudit,
    LickReceiptVerifier,
    TransactionBlueprintVerifier,
    canonical_receipt,
    build_lick_blueprint_verifier,
)
from korenet_infrastructure.sovereign._evidence import canonical_sha256, lick_sign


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


def signed_evidence(key):
    receipts = evidence()
    for receipt in receipts:
        payload = json.loads(canonical_receipt(receipt))
        receipt["signature"] = lick_sign(key, canonical_sha256(payload), payload)
    return receipts


def test_real_lick_signatures_and_durable_audit_adapter(tmp_path):
    key = secrets.token_bytes(32)
    lookups = []

    def resolve(tenant):
        lookups.append(tenant)
        return key

    engine, _, errors, notifications = verifier()
    engine.verify_signature = LickReceiptVerifier(resolve)
    engine.emit_audit = LickEvidenceAudit(resolve, tmp_path)
    result = evaluate(engine, signed_evidence(key))
    assert result["status"] == "PASS" and not errors and not notifications
    assert lookups == ["fixture-tenant"] * 8
    packs = list(tmp_path.rglob("*.json"))
    assert len(packs) == 1
    pack = json.loads(packs[0].read_text(encoding="utf-8"))
    payload = pack["evidence"]
    assert payload["executionAuthorized"] is False
    assert payload["scopeSha256"] == result["scopeSha256"]
    assert [item["verifiedEvidenceSha256"] for item in payload["findings"]] == [
        item["evidenceSha256"] for item in signed_evidence(key)
    ]
    assert canonical_sha256(payload) == pack["canonical_sha256"]
    assert (
        lick_sign(key, pack["canonical_sha256"], payload) == pack["lick_signature_hex"]
    )
    assert key.hex() not in packs[0].read_text(encoding="utf-8")


def test_real_lick_wrong_tenant_key_cannot_verify():
    receipts = signed_evidence(secrets.token_bytes(32))
    engine, *_ = verifier()
    engine.verify_signature = LickReceiptVerifier(
        lambda tenant: secrets.token_bytes(32)
    )
    result = evaluate(engine, receipts)
    assert result["status"] == "FAIL"
    assert "SIGNATURE_NOT_VERIFIED" in result["findings"][0]["reasons"]


def test_real_lick_tampering_fails_even_when_digest_is_recomputed():
    key = secrets.token_bytes(32)
    receipts = signed_evidence(key)
    receipts[0]["receiptId"] = "tampered"
    receipts[0]["evidenceSha256"] = hashlib.sha256(
        canonical_receipt(receipts[0])
    ).hexdigest()
    engine, *_ = verifier()
    engine.verify_signature = LickReceiptVerifier(lambda tenant: key)
    result = evaluate(engine, receipts)
    assert result["status"] == "FAIL"
    assert "SIGNATURE_NOT_VERIFIED" in result["findings"][0]["reasons"]


@pytest.mark.parametrize("key", [b"", None, "not-key-bytes", secrets.token_bytes(16)])
def test_lick_adapter_rejects_missing_or_weak_keys(key):
    receipt = evidence()[0]
    adapter = LickReceiptVerifier(lambda tenant: key)
    with pytest.raises(ValueError, match="tenant-scoped LICK key"):
        adapter(canonical_receipt(receipt), "0" * 64, "fixture-tenant")


def test_lick_adapter_scope_mismatch_never_resolves_another_tenants_key():
    def forbidden(tenant):
        pytest.fail("Mismatched tenant must not reach key resolution")

    adapter = LickReceiptVerifier(forbidden)
    assert (
        adapter(canonical_receipt(evidence()[0]), "0" * 64, "different-tenant") is False
    )


def test_evidence_auditor_requires_explicit_directory_and_propagates_write_failure(
    tmp_path, monkeypatch
):
    from pathlib import Path
    import korenet_infrastructure.sovereign.transaction_blueprint as blueprint

    with pytest.raises(ValueError):
        LickEvidenceAudit(lambda tenant: secrets.token_bytes(32), Path("relative"))

    def unavailable(*args):
        raise OSError("private filesystem information")

    monkeypatch.setattr(blueprint, "seal_phase", unavailable)
    engine, _, errors, notifications = verifier()
    engine.emit_audit = LickEvidenceAudit(
        lambda tenant: secrets.token_bytes(32), tmp_path
    )
    result = evaluate(engine, evidence())
    assert result["status"] == "FAIL" and result["auditStatus"] == "FAILED"
    assert len(errors) == len(notifications) == 1
    assert "private filesystem" not in str((result, errors, notifications))


def test_composed_verifier_binds_audit_to_transaction_without_exposing_identifier(
    tmp_path,
):
    key = secrets.token_bytes(32)
    errors, notifications = [], []
    engine = build_lick_blueprint_verifier(
        resolve_tenant_key=lambda tenant: key,
        evidence_root=tmp_path,
        publish_error=lambda topic, report: errors.append(report),
        notify=notifications.append,
        max_age_seconds=60,
    )
    first = evaluate(engine, signed_evidence(key))
    second_receipts = evidence()
    for receipt in second_receipts:
        receipt["transactionId"] = "different-fixture-transaction"
        canonical = canonical_receipt(receipt)
        receipt["evidenceSha256"] = hashlib.sha256(canonical).hexdigest()
        payload = json.loads(canonical)
        receipt["signature"] = lick_sign(key, canonical_sha256(payload), payload)
    second = evaluate(
        engine, second_receipts, transaction_id="different-fixture-transaction"
    )
    assert first["status"] == second["status"] == "PASS"
    assert first["scopeSha256"] != second["scopeSha256"]
    assert len(list(tmp_path.rglob("*.json"))) == 2
    assert "different-fixture-transaction" not in json.dumps(second)
    assert not errors and not notifications


def test_failed_receipt_cannot_be_presented_as_verified_hash():
    engine, *_ = verifier(signature=lambda *args: False)
    result = evaluate(engine, evidence())
    assert all(item["verifiedEvidenceSha256"] is None for item in result["findings"])


def test_signature_callback_cannot_change_verified_input_hash():
    receipts = evidence()
    original_hash = receipts[0]["evidenceSha256"]

    def mutable_adapter(*args):
        receipts[0]["evidenceSha256"] = "0" * 64
        return True

    engine, *_ = verifier(signature=mutable_adapter)
    result = evaluate(engine, receipts)
    assert result["status"] == "PASS"
    assert result["findings"][0]["verifiedEvidenceSha256"] == original_hash


def test_audit_callback_cannot_grant_authority_or_change_result():
    def mutable_adapter(report):
        report["executionAuthorized"] = True
        report["findings"].clear()

    engine, *_ = verifier(audit=mutable_adapter)
    result = evaluate(engine, evidence())
    assert result["status"] == "PASS" and result["executionAuthorized"] is False
    assert len(result["findings"]) == len(STAGES)


def test_eventbus_callback_cannot_change_notification_or_verdict():
    engine, _, _, notifications = verifier()

    def mutable_adapter(topic, report):
        report["executionAuthorized"] = True
        report["status"] = "PASS"
        report["findings"].clear()

    engine.publish_error = mutable_adapter
    result = evaluate(engine, [])
    assert result["status"] == "FAIL" and result["executionAuthorized"] is False
    assert len(result["findings"]) == len(STAGES)
    assert notifications[0]["status"] == "FAIL"
    assert notifications[0]["executionAuthorized"] is False


def test_key_provider_failure_is_not_misreported_as_malformed_receipt():
    key = secrets.token_bytes(32)

    def unavailable(tenant):
        raise ValueError("private provider configuration")

    engine, _, errors, notifications = verifier()
    engine.verify_signature = LickReceiptVerifier(unavailable)
    result = evaluate(engine, signed_evidence(key))
    reasons = result["findings"][0]["reasons"]
    assert "VERIFICATION_ADAPTER_FAILED" in reasons
    assert "MALFORMED_RECEIPT" not in reasons
    assert "private provider" not in str((result, errors, notifications))

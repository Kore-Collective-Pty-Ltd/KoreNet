import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from korenet_infrastructure.engines.lick_engine import LICKEngine
from korenet_infrastructure.services.receipt_dependency_evaluator import (
    discover_receipts,
    evaluate_receipt_dependencies,
    evaluate_receipt_matrix,
)

SIGNING_KEY = "test-release777-lick-secret"


def _receipt(receipt_type, correlation_id, *, observed_at=None, evidence_id=None):
    evidence = {"source": "unit-test", "evidenceId": evidence_id or receipt_type}
    unsigned = {
        "receiptId": f"TEST-{receipt_type}-{evidence['evidenceId']}",
        "receiptType": receipt_type,
        "releaseClass": "777",
        "status": "PASS",
        "correlationId": correlation_id,
        "evidence": evidence,
        "evidenceDigest": hashlib.sha256(
            json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "observedAt": observed_at
        or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "issuer": "unit-test-signer",
        "synthetic": False,
        "revoked": False,
        "runtimeMatch": True,
        "conflictFree": True,
    }
    if receipt_type == "RUNTIME_HANDLER":
        unsigned["runtimeVerified"] = True
    signed = LICKEngine(root_secret=SIGNING_KEY).sign(unsigned, variant="universal")
    return {
        **unsigned,
        "signature": {
            "signature": signed.signature,
            "timestamp": signed.timestamp,
            "variant": signed.variant,
        },
    }


def _go_live_receipts(correlation_id):
    receipt_types = [
        "ENTRA_BINDING",
        "APIM_BINDING",
        "MANAGED_IDENTITY",
        "KEY_CUSTODY",
        "SSH_HOST_PIN",
        "SAS_PUBKEY_REG",
        "SFTP_AUTH",
        "RUNTIME_HANDLER",
    ]
    return {
        receipt_type: _receipt(receipt_type, correlation_id)
        for receipt_type in receipt_types
    }


def test_receipt_matrix_missing_receipts_hold():
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts={},
        correlation_id=str(uuid.uuid4()),
    )
    assert result["status"] == "HOLD"
    assert result["executionAuthorized"] is False
    assert result["activationPerformed"] is False
    assert result["blockingReasons"]


def test_receipt_matrix_requires_current_signed_receipts(monkeypatch):
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", SIGNING_KEY)
    correlation_id = str(uuid.uuid4())
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts=_go_live_receipts(correlation_id),
        correlation_id=correlation_id,
    )
    assert result["status"] == "PASS"
    assert result["eligibility"] == "READY_FOR_GOVERNED_HANDOFF"
    assert result["executionAuthorized"] is False
    assert result["activationPerformed"] is False


def test_receipt_matrix_rejects_tampered_signature(monkeypatch):
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", SIGNING_KEY)
    correlation_id = str(uuid.uuid4())
    receipt = _receipt("ENTRA_BINDING", correlation_id)
    receipt["issuer"] = "forged-issuer"
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts={"ENTRA_BINDING": receipt},
        correlation_id=correlation_id,
    )
    assert result["status"] == "HOLD"
    assert "INVALID_RECEIPT:ENTRA_BINDING" in result["blockingReasons"]
    assert (
        "LICK_SIGNATURE_INVALID"
        in result["receiptFindings"]["ENTRA_BINDING"]["reasons"]
    )


def test_receipt_matrix_rejects_stale_and_cross_correlation_receipts(monkeypatch):
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", SIGNING_KEY)
    correlation_id = str(uuid.uuid4())
    stale = _receipt(
        "ENTRA_BINDING",
        correlation_id,
        observed_at=(datetime.now(timezone.utc) - timedelta(hours=2))
        .isoformat()
        .replace("+00:00", "Z"),
    )
    mismatch = _receipt("APIM_BINDING", str(uuid.uuid4()))
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts={"ENTRA_BINDING": stale, "APIM_BINDING": mismatch},
        correlation_id=correlation_id,
    )
    assert result["receiptFindings"]["ENTRA_BINDING"]["reasons"] == ["RECEIPT_STALE"]
    assert (
        "CORRELATION_ID_MISMATCH"
        in result["receiptFindings"]["APIM_BINDING"]["reasons"]
    )
    assert result["status"] == "HOLD"


def test_receipt_matrix_rejects_conflicting_duplicate_types(monkeypatch):
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", SIGNING_KEY)
    correlation_id = str(uuid.uuid4())
    first = _receipt("ENTRA_BINDING", correlation_id, evidence_id="first")
    second = _receipt("ENTRA_BINDING", correlation_id, evidence_id="second")
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts=[first, second],
        correlation_id=correlation_id,
    )
    assert result["status"] == "HOLD"
    assert result["receiptFindings"]["ENTRA_BINDING"]["reasons"] == [
        "CONFLICTING_DUPLICATE_RECEIPT"
    ]


def test_full_receipt_matrix_reports_every_function_without_authorizing_execution(
    monkeypatch,
):
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", SIGNING_KEY)
    result = evaluate_receipt_matrix(receipts={}, correlation_id=str(uuid.uuid4()))
    assert result["status"] == "HOLD"
    assert "korenet.sas.transaction.execute" in result["functions"]
    assert result["executionAuthorized"] is False
    assert result["activationPerformed"] is False


def test_receipt_discovery_rejects_malformed_files_and_symlinks(tmp_path):
    (tmp_path / "valid.json").write_text(
        json.dumps({"receiptType": "ENTRA_BINDING", "receiptId": "valid"}),
        encoding="utf-8",
    )
    (tmp_path / "invalid.json").write_text("{", encoding="utf-8")
    receipts, issues = discover_receipts(tmp_path)
    assert len(receipts) == 1
    assert issues == ["INVALID_DISCOVERED_RECEIPT_FILE"]

import uuid

from korenet_infrastructure.services.receipt_dependency_evaluator import (
    evaluate_receipt_dependencies,
)


def _receipt(receipt_type, correlation_id):
    return {
        "receiptId": f"TEST-{receipt_type}",
        "receiptType": receipt_type,
        "releaseClass": "777",
        "status": "PASS",
        "correlationId": correlation_id,
        "evidenceDigest": "a" * 64,
        "observedAt": "2026-11-29T14:00:00Z",
        "synthetic": False,
        "revoked": False,
        "runtimeMatch": True,
        "conflictFree": True,
    }


def test_receipt_matrix_missing_receipts_hold():
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts={},
        correlation_id=str(uuid.uuid4()),
    )
    assert result["status"] == "HOLD"
    assert result["executionAuthorized"] is False
    assert result["blockingReasons"]


def test_receipt_matrix_passes_complete_receipts():
    correlation_id = str(uuid.uuid4())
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
    receipts = {
        receipt_type: _receipt(receipt_type, correlation_id)
        for receipt_type in receipt_types
    }
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts=receipts,
        correlation_id=correlation_id,
    )
    assert result["status"] == "PASS"
    assert result["executionAuthorized"] is True
    assert result["synthetic"] is False


def test_receipt_matrix_rejects_synthetic_receipt():
    correlation_id = str(uuid.uuid4())
    receipt = _receipt("ENTRA_BINDING", correlation_id)
    receipt["synthetic"] = True
    result = evaluate_receipt_dependencies(
        function_name="korenet.sas.evidencepac.go_live",
        receipts={"ENTRA_BINDING": receipt},
        correlation_id=correlation_id,
    )
    assert result["status"] == "HOLD"
    assert "INVALID_RECEIPT:ENTRA_BINDING" in result["blockingReasons"]

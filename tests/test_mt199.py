import json

from Scripts.mt199_sender import prepare_mt199, validate_tx


def make_sample_tx(with_signature=False):
    tx = {
        "transaction": {
            "koreId": "K-123",
            "uetr": "1111-2222-3333",
            "amount": "1000",
            "currency": "USD",
            "destination": {"vaultId": "V-1", "pid": "P-1"},
        }
    }
    if with_signature:
        tx["signature"] = {"timestamp": "2025-09-26T00:00:00Z", "signedHash": "abc"}
    return tx


def test_prepare_mt199_contains_expected_fields():
    tx = make_sample_tx(with_signature=True)
    mt = prepare_mt199(tx)
    assert "KoreID: K-123" in mt
    assert "Amount: 1000 USD" in mt
    assert "VaultID: V-1" in mt
    assert "PID: P-1" in mt


def test_validate_tx_missing_fields():
    tx = {}
    issues = validate_tx(tx)
    assert "Missing transaction object" in issues


def test_validate_tx_ok():
    tx = make_sample_tx()
    issues = validate_tx(tx)
    # missing signature will be present but not others
    assert "Missing signature" in issues
    # Ensure vaultId, pid and koreId are NOT reported missing for this sample
    assert (
        all(
            i not in issues
            for i in ["Missing vaultId", "Missing pid", "Missing koreId"]
        )
        is True
    )

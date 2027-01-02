"""Exercise the credential export boundary without importing an executor."""

from credential_export_redaction import redact_wallet_key_material


def test_redacts_nested_wallet_keys_without_mutating_original():
    original = {
        "eth_wallet": {
            "address": "fixture-address",
            "private_key": "fixture-only-key-material",
            "key_vault_reference": "fixture-only-reference",
        },
        "results": {
            "wallets": [{"ETH-Private-Key": "fixture-only-nested-key"}],
            "public_key": "fixture-public-value",
            "anchor_hash": "fixture-hash",
        },
    }
    result = redact_wallet_key_material(original)
    assert result["eth_wallet"]["private_key"] is None
    assert result["results"]["wallets"][0]["ETH-Private-Key"] is None
    assert result["eth_wallet"]["address"] == "fixture-address"
    assert result["eth_wallet"]["key_vault_reference"] == "fixture-only-reference"
    assert result["results"]["public_key"] == "fixture-public-value"
    assert result["results"]["anchor_hash"] == "fixture-hash"
    assert original["eth_wallet"]["private_key"] == "fixture-only-key-material"
    assert (
        original["results"]["wallets"][0]["ETH-Private-Key"]
        == "fixture-only-nested-key"
    )


def test_empty_and_already_redacted_values():
    assert redact_wallet_key_material(None) is None
    assert redact_wallet_key_material({"private_key": None, "wallets": []}) == {
        "private_key": None,
        "wallets": [],
    }

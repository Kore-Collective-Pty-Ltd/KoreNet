"""Self-contained tests (no chain required).

Validates that the off-chain digest encoding is stable and that locally
produced federation signatures recover to the signing address under the same
EIP-191 scheme the contracts use (toEthSignedMessageHash(digest).recover).
"""
from eth_account import Account
from eth_account.messages import encode_defunct
from eth_utils import keccak

from korebridge_relayer.digests import (
    MINT_DOMAIN,
    RELEASE_DOMAIN,
    asset_key,
    bytes32_to_address,
    lock_key,
    mint_digest,
)
from korebridge_relayer.federation import LocalFederationSigner

# Deterministic throwaway test keys (NOT secrets \x97 anvil/hardhat defaults).
KEY_A = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"
KEY_B = "0x5de4111afa1a4b94908f83103eb1f1706367c2e68ca870fc3fb9a804cdab365a"


def test_domain_constants_match_solidity_strings():
    assert MINT_DOMAIN == keccak(text="KORE_LOCKMINT_MINT_V1")
    assert RELEASE_DOMAIN == keccak(text="KORE_ESCROWVAULT_RELEASE_V1")


def test_keys_are_deterministic_bytes32():
    assert len(asset_key(1, "0x" + "00" * 20)) == 32
    assert len(lock_key(1, 42)) == 32
    # Same inputs -> same key (consumed-lock idempotency depends on this).
    assert lock_key(11155111, 7) == lock_key(11155111, 7)
    assert lock_key(11155111, 7) != lock_key(11155111, 8)


def test_bytes32_to_address_lower20():
    addr = Account.from_key(KEY_A).address
    b32 = bytes(12) + bytes.fromhex(addr[2:])
    assert bytes32_to_address(b32).lower() == addr.lower()


def test_local_federation_signatures_recover_to_signers():
    threshold = 2
    signer = LocalFederationSigner([KEY_A, KEY_B], threshold)
    digest = mint_digest(
        dest_chain_id=11155111,
        bridge_address="0x" + "11" * 20,
        origin_chain_id=1,
        lock_id=5,
        wrapped="0x" + "22" * 20,
        recipient=Account.from_key(KEY_A).address,
        amount=1000,
    )
    sigs = signer.sign(digest)
    assert len(sigs) == threshold

    message = encode_defunct(primitive=digest)
    recovered = {Account.recover_message(message, signature=s).lower() for s in sigs}
    expected = {Account.from_key(KEY_A).address.lower(), Account.from_key(KEY_B).address.lower()}
    assert recovered == expected

"""Off-chain replicas of the on-chain digest/key computations.

These MUST match the Solidity exactly or federation signatures will not
recover under the contract's verification. See:
  - EscrowVault.releaseDigest / burnKey
  - LockMintBridge.mintDigest / lockKey / assetKey
"""
from __future__ import annotations

from eth_abi import encode
from eth_utils import keccak, to_checksum_address

# domain separators (keccak256 of the literal strings used in the contracts)
MINT_DOMAIN = keccak(text="KORE_LOCKMINT_MINT_V1")
RELEASE_DOMAIN = keccak(text="KORE_ESCROWVAULT_RELEASE_V1")


def asset_key(origin_chain_id: int, origin_token: str) -> bytes:
    """LockMintBridge.assetKey(originChainId, originToken)."""
    return keccak(encode(["uint256", "address"], [origin_chain_id, to_checksum_address(origin_token)]))


def lock_key(origin_chain_id: int, lock_id: int) -> bytes:
    """LockMintBridge.lockKey(originChainId, lockId)."""
    return keccak(encode(["uint256", "uint256"], [origin_chain_id, lock_id]))


def burn_key(dest_chain_id: int, burn_id: int) -> bytes:
    """EscrowVault.burnKey(destChainId, burnId)."""
    return keccak(encode(["uint256", "uint256"], [dest_chain_id, burn_id]))


def mint_digest(
    dest_chain_id: int,
    bridge_address: str,
    origin_chain_id: int,
    lock_id: int,
    wrapped: str,
    recipient: str,
    amount: int,
) -> bytes:
    """LockMintBridge.mintDigest(...) computed with the dest bridge's chainid+address."""
    return keccak(
        encode(
            ["bytes32", "uint256", "address", "uint256", "uint256", "address", "address", "uint256"],
            [
                MINT_DOMAIN,
                dest_chain_id,
                to_checksum_address(bridge_address),
                origin_chain_id,
                lock_id,
                to_checksum_address(wrapped),
                to_checksum_address(recipient),
                amount,
            ],
        )
    )


def release_digest(
    source_chain_id: int,
    vault_address: str,
    dest_chain_id: int,
    burn_id: int,
    asset: str,
    recipient: str,
    amount: int,
) -> bytes:
    """EscrowVault.releaseDigest(...) computed with the source vault's chainid+address."""
    return keccak(
        encode(
            ["bytes32", "uint256", "address", "uint256", "uint256", "address", "address", "uint256"],
            [
                RELEASE_DOMAIN,
                source_chain_id,
                to_checksum_address(vault_address),
                dest_chain_id,
                burn_id,
                to_checksum_address(asset),
                to_checksum_address(recipient),
                amount,
            ],
        )
    )


def bytes32_to_address(b32: bytes) -> str:
    """Lower 20 bytes of a bytes32 destRecipient/originRecipient to EVM address."""
    if isinstance(b32, str):
        b32 = bytes.fromhex(b32[2:] if b32.startswith("0x") else b32)
    if len(b32) != 32:
        raise ValueError(f"expected 32 bytes, got {len(b32)}")
    return to_checksum_address("0x" + b32[-20:].hex())

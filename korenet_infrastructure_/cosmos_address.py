"""Cosmos SDK account-address derivation.

This module is intentionally lightweight: runbook executors can derive a
Cosmos bech32 address without importing the full KoreSafe provisioning stack
or its authority/evidence dependencies.
"""

from __future__ import annotations

import hashlib
from typing import List

from eth_keys import keys as _eth_keys

_BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


class CosmosAddressDerivationError(ValueError):
    """Raised when a Cosmos account address cannot be derived safely."""


def _hash160(data: bytes) -> bytes:
    sha = hashlib.sha256(data).digest()
    try:
        ripe = hashlib.new("ripemd160")
    except ValueError:
        try:
            from Crypto.Hash import RIPEMD160  # type: ignore
        except Exception as exc:
            raise CosmosAddressDerivationError(
                "Cosmos address derivation requires RIPEMD-160 support from OpenSSL or pycryptodome."
            ) from exc
        h = RIPEMD160.new()
        h.update(sha)
        return h.digest()
    ripe.update(sha)
    return ripe.digest()


def _bech32_polymod(values: List[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for value in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ value
        for i, generator in enumerate(generators):
            if (top >> i) & 1:
                chk ^= generator
    return chk


def _bech32_hrp_expand(hrp: str) -> List[int]:
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]


def _bech32_create_checksum(hrp: str, data: List[int]) -> List[int]:
    values = _bech32_hrp_expand(hrp) + data
    polymod = _bech32_polymod(values + [0, 0, 0, 0, 0, 0]) ^ 1
    return [(polymod >> (5 * (5 - i))) & 31 for i in range(6)]


def _convertbits(data: bytes, frombits: int, tobits: int, pad: bool = True) -> List[int]:
    acc = 0
    bits = 0
    ret: List[int] = []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        if value < 0 or value >> frombits:
            raise CosmosAddressDerivationError("invalid value during bech32 conversion.")
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        raise CosmosAddressDerivationError("invalid padding during bech32 conversion.")
    return ret


def derive_cosmos_bech32_address(private_key_bytes: bytes, *, hrp: str) -> str:
    """Derive a Cosmos-SDK secp256k1 account address.

    Cosmos account addresses are bech32(HRP, RIPEMD160(SHA256(compressed
    secp256k1 public key))). Unlike BTC SegWit there is no leading witness
    version byte in the bech32 data payload.
    """
    if not isinstance(hrp, str) or not hrp or len(hrp) > 83:
        raise CosmosAddressDerivationError("Cosmos bech32 hrp must be 1-83 characters.")
    if hrp != hrp.lower() or not hrp.isalnum():
        raise CosmosAddressDerivationError("Cosmos bech32 hrp must be lowercase alphanumeric.")
    if len(private_key_bytes) != 32:
        raise CosmosAddressDerivationError(
            "Cosmos derivation expects a 32-byte secp256k1 private key."
        )
    compressed_public_key = _eth_keys.PrivateKey(private_key_bytes).public_key.to_compressed_bytes()
    account_bytes = _hash160(compressed_public_key)
    data = _convertbits(account_bytes, 8, 5)
    combined = data + _bech32_create_checksum(hrp, data)
    return hrp + "1" + "".join(_BECH32_ALPHABET[d] for d in combined)

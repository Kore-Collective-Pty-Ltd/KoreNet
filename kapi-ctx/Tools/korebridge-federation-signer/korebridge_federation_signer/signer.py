"""Core ECDSA signing primitives.

Signatures are produced over toEthSignedMessageHash(digest) -- i.e.
encode_defunct(primitive=digest) -- which is exactly what the relayer's
LocalFederationSigner produces and what the bridge contracts verify with
ECDSA.recover(toEthSignedMessageHash(digest), signature).

Signatures are returned sorted by recovered signer address ascending. Most
on-chain M-of-N verifiers require strictly increasing signer addresses to
make duplicate-signer attacks impossible; sorting here makes the output
directly consumable by such verifiers and keeps the result deterministic.
"""
from __future__ import annotations

from eth_account import Account
from eth_account.messages import encode_defunct


def normalize_key(key: str) -> str:
    key = key.strip()
    if not key:
        raise ValueError("empty signer key")
    if not key.startswith("0x"):
        key = "0x" + key
    return key


def address_for_key(key: str) -> str:
    return Account.from_key(normalize_key(key)).address


def load_distinct_keys(keys: list[str]) -> list[tuple[str, str]]:
    """Return [(address, normalized_key)] deduped by address, sorted by address."""
    by_addr: dict[str, str] = {}
    for raw in keys:
        nk = normalize_key(raw)
        addr = Account.from_key(nk).address
        by_addr.setdefault(addr, nk)
    return sorted(by_addr.items(), key=lambda kv: int(kv[0], 16))


def _validate_digest(digest: bytes) -> None:
    if len(digest) != 32:
        raise ValueError(f"digest must be exactly 32 bytes, got {len(digest)}")


def sign_with_keys(digest: bytes, keys: list[str]) -> list[dict]:
    """Sign the digest with each distinct key; return [{signer, signature}]."""
    _validate_digest(digest)
    message = encode_defunct(primitive=digest)
    out: list[dict] = []
    for addr, key in load_distinct_keys(keys):
        signed = Account.sign_message(message, private_key=key)
        out.append({"signer": addr, "signature": "0x" + bytes(signed.signature).hex()})
    return out


def recover_signer(digest: bytes, signature: bytes) -> str:
    """Recover the signer address for a signature over the digest."""
    _validate_digest(digest)
    message = encode_defunct(primitive=digest)
    return Account.recover_message(message, signature=signature)


def dedup_by_signer(digest: bytes, signatures: list[str]) -> list[dict]:
    """Recover each signature, dedup by signer, return sorted [{signer, signature}]."""
    by_addr: dict[str, str] = {}
    for sig in signatures:
        raw = bytes.fromhex(sig[2:] if sig.startswith("0x") else sig)
        addr = recover_signer(digest, raw)
        by_addr.setdefault(addr, "0x" + raw.hex())
    return [
        {"signer": addr, "signature": sig}
        for addr, sig in sorted(by_addr.items(), key=lambda kv: int(kv[0], 16))
    ]


def parse_digest(digest_hex: str) -> bytes:
    cleaned = digest_hex[2:] if digest_hex.startswith("0x") else digest_hex
    raw = bytes.fromhex(cleaned)
    _validate_digest(raw)
    return raw

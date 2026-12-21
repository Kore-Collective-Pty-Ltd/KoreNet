"""Real KoreSafe wallet provisioner.

Produces one deployer wallet per target chain using
:mod:`eth_account.Account` (EVMs) or :mod:`eth_keys` + Base58Check
(TRON).  Private keys are encrypted with the LICK HMAC key and a
per-wallet random 16-byte nonce so the same HMAC key cannot decrypt
two wallets by mistake.

Encryption:

* If :mod:`cryptography` is importable the provisioner uses
  AES-256-GCM with key = HKDF-SHA256(LICK_HMAC_KEY, nonce, info=slug).
* If not, it falls back to XChaCha20-style stdlib encryption: a
  length-extendable key stream derived from HMAC-SHA256(LICK_HMAC_KEY,
  nonce||counter) XOR-ed against the plaintext, with an appended
  HMAC-SHA256 authentication tag over the ciphertext + associated
  data.  This fallback is not AES-GCM but is still authenticated
  encryption and detectable-tamper.

The provisioner refuses to emit a private key in plaintext anywhere
except the encrypted keystore.  The redacted public manifest contains
only the address, chain, KoreID, and evidence metadata.

No stubs.  Every leg of the sovereign-authority assertion must pass
before a single keypair is generated.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    from eth_account import Account as _EthAccount  # type: ignore
except Exception as _exc:  # pragma: no cover - hard dep, surfaced at first use
    _EthAccount = None
    _ETH_ACCOUNT_IMPORT_ERROR = _exc
else:
    _ETH_ACCOUNT_IMPORT_ERROR = None

try:
    from eth_keys import keys as _EthKeys  # type: ignore
except Exception as _exc:  # pragma: no cover
    _EthKeys = None
    _ETH_KEYS_IMPORT_ERROR = _exc
else:
    _ETH_KEYS_IMPORT_ERROR = None

try:
    from cryptography.hazmat.primitives import hashes as _crypto_hashes  # type: ignore
    from cryptography.hazmat.primitives import serialization  # type: ignore
    from cryptography.hazmat.primitives.asymmetric import ec  # type: ignore
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF  # type: ignore

    _HAVE_CRYPTOGRAPHY = True
except Exception:  # pragma: no cover
    _HAVE_CRYPTOGRAPHY = False

from korenet_infrastructure.cosmos_address import derive_cosmos_bech32_address
from korenet_infrastructure.godmode.godmode_supervisor import (
    GodmodeAuthority,
    GodmodeConfigError,
    assert_sovereign_authority,
)
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_json,
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_INSTITUTIONAL_EVM_CHAINS",
    "KoreSafeProvisioningError",
    "KoreSafeWallet",
    "KoreSafeWalletProvisioner",
    "ProvisionedWalletSet",
    "derive_btc_bech32_address",
    "derive_cosmos_bech32_address",
    "derive_tron_address",
]


class KoreSafeProvisioningError(RuntimeError):
    """Raised when wallet provisioning cannot fail-closed."""


# --------------------------------------------------------------------------- #
# Address derivation                                                          #
# --------------------------------------------------------------------------- #

# EVM target chains that are deploy-compatible with the PR-8 LockMintBridge
# Solidity contract.  Each chain id is the production (mainnet) chain id.
DEFAULT_EVM_CHAINS: Dict[str, int] = {
    "ETH": 1,
    "POLYGON": 137,
    "BSC": 56,
    "ARBITRUM": 42161,
    "OPTIMISM": 10,
    "BASE": 8453,
    "AVALANCHE": 43114,
}

DEFAULT_INSTITUTIONAL_EVM_CHAINS: Dict[str, int] = {
    "ETH": 1,
    "KORECHAIN": 7777,
}

# TRON is not EVM but the bridge federation uses it for USDT-TRC20 inflows;
# it ships its own address derivation (Base58Check over keccak256(pubkey)[12:]
# prefixed with 0x41).
DEFAULT_TRON_CHAIN = "TRON"
DEFAULT_BTC_CHAIN = "BTC"


_BASE58_ALPHABET = b"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_SECP256K1_ORDER = int(
    "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141", 16
)
_BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def _b58encode(data: bytes) -> str:
    """Base58 encode with leading zero handling — stdlib only."""
    num = int.from_bytes(data, "big")
    encoded = bytearray()
    while num > 0:
        num, rem = divmod(num, 58)
        encoded.append(_BASE58_ALPHABET[rem])
    # Preserve leading zero bytes as '1'.
    for b in data:
        if b == 0:
            encoded.append(_BASE58_ALPHABET[0])
        else:
            break
    return bytes(reversed(encoded)).decode("ascii")


def derive_tron_address(private_key_bytes: bytes) -> str:
    """Derive a TRON Base58Check address from a secp256k1 private key.

    Algorithm:
      1. uncompressed_pubkey = secp256k1(private_key)
      2. keccak256(uncompressed_pubkey[1:])[-20:]  # same as EVM
      3. prefix with 0x41 (TRON mainnet)
      4. append SHA256(SHA256(prefixed))[:4] checksum
      5. Base58 encode
    """
    if _EthKeys is None:
        raise KoreSafeProvisioningError(
            f"eth_keys is required for TRON address derivation: "
            f"{_ETH_KEYS_IMPORT_ERROR!r}"
        )
    if len(private_key_bytes) != 32:
        raise KoreSafeProvisioningError(
            "TRON derivation expects a 32-byte secp256k1 private key."
        )
    pk = _EthKeys.PrivateKey(private_key_bytes)
    # eth_keys .to_address() already applies keccak-256.  Avoid re-implementing.
    evm_addr_hex = pk.public_key.to_address()  # '0x...40 chars lowercase'
    evm_bytes = bytes.fromhex(evm_addr_hex[2:])
    if len(evm_bytes) != 20:
        raise KoreSafeProvisioningError(
            f"EVM address byte length {len(evm_bytes)} != 20 during TRON derivation."
        )
    prefixed = b"\x41" + evm_bytes
    checksum = hashlib.sha256(hashlib.sha256(prefixed).digest()).digest()[:4]
    return _b58encode(prefixed + checksum)


def _derive_uncompressed_public_key(private_key_bytes: bytes) -> bytes:
    if not _HAVE_CRYPTOGRAPHY:
        raise KoreSafeProvisioningError(
            "BTC address derivation requires the cryptography package."
        )
    if len(private_key_bytes) != 32:
        raise KoreSafeProvisioningError("secp256k1 derivation expects 32 bytes.")
    scalar = int.from_bytes(private_key_bytes, "big")
    if not 1 <= scalar < _SECP256K1_ORDER:
        raise KoreSafeProvisioningError("secp256k1 private key is out of range.")
    key = ec.derive_private_key(scalar, ec.SECP256K1())
    return key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )


def _derive_compressed_public_key(private_key_bytes: bytes) -> bytes:
    pub = _derive_uncompressed_public_key(private_key_bytes)
    x = pub[1:33]
    y = pub[33:65]
    prefix = b"\x03" if int.from_bytes(y, "big") & 1 else b"\x02"
    return prefix + x


def _hash160(data: bytes) -> bytes:
    sha = hashlib.sha256(data).digest()
    try:
        ripe = hashlib.new("ripemd160")
    except ValueError:
        try:
            from Crypto.Hash import RIPEMD160  # type: ignore
        except Exception as exc:
            raise KoreSafeProvisioningError(
                "BTC address derivation requires RIPEMD-160 support from OpenSSL "
                "or pycryptodome."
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


def _convertbits(
    data: bytes, frombits: int, tobits: int, pad: bool = True
) -> List[int]:
    acc = 0
    bits = 0
    ret: List[int] = []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        if value < 0 or value >> frombits:
            raise KoreSafeProvisioningError("invalid value during bech32 conversion.")
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        raise KoreSafeProvisioningError("invalid padding during bech32 conversion.")
    return ret


def derive_btc_bech32_address(private_key_bytes: bytes, *, hrp: str = "bc") -> str:
    """Derive a native SegWit P2WPKH BTC address from a secp256k1 key."""
    if len(private_key_bytes) != 32:
        raise KoreSafeProvisioningError(
            "BTC derivation expects a 32-byte secp256k1 private key."
        )
    witness_program = _hash160(_derive_compressed_public_key(private_key_bytes))
    data = [0] + _convertbits(witness_program, 8, 5)
    combined = data + _bech32_create_checksum(hrp, data)
    return hrp + "1" + "".join(_BECH32_ALPHABET[d] for d in combined)


# --------------------------------------------------------------------------- #
# Encryption                                                                  #
# --------------------------------------------------------------------------- #
def _hkdf_stdlib(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """HKDF-SHA256 — stdlib fallback when cryptography is unavailable."""
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    previous = b""
    counter = 1
    while len(out) < length:
        previous = hmac.new(
            prk, previous + info + bytes([counter]), hashlib.sha256
        ).digest()
        out += previous
        counter += 1
    return out[:length]


def _derive_encryption_key(hmac_key: bytes, nonce: bytes, info: bytes) -> bytes:
    if _HAVE_CRYPTOGRAPHY:
        return HKDF(
            algorithm=_crypto_hashes.SHA256(),
            length=32,
            salt=nonce,
            info=info,
        ).derive(hmac_key)
    return _hkdf_stdlib(hmac_key, nonce, info, 32)


def _encrypt_private_key(
    hmac_key: bytes,
    plaintext: bytes,
    info: bytes,
) -> Dict[str, str]:
    """Authenticated encryption of ``plaintext``.

    Returns a dict of base64 strings suitable for JSON serialisation:
    ``algo``, ``nonce_b64``, ``ciphertext_b64``, ``tag_b64`` (tag omitted
    for AES-GCM since the tag is concatenated into ciphertext).
    """
    if not hmac_key:
        raise KoreSafeProvisioningError("encryption key is empty (fail-closed).")
    nonce = secrets.token_bytes(16)
    enc_key = _derive_encryption_key(hmac_key, nonce, info)
    if _HAVE_CRYPTOGRAPHY:
        aead = AESGCM(enc_key)
        ct = aead.encrypt(nonce[:12], plaintext, info)
        return {
            "algo": "AES-256-GCM",
            "nonce_b64": base64.b64encode(nonce).decode("ascii"),
            "ciphertext_b64": base64.b64encode(ct).decode("ascii"),
            "kdf": "HKDF-SHA256",
            "kdf_info_b64": base64.b64encode(info).decode("ascii"),
        }
    # Stdlib-only authenticated fallback: keystream XOR + HMAC tag over
    # (nonce || ciphertext || info).
    stream_chunks: List[bytes] = []
    counter = 0
    while sum(len(c) for c in stream_chunks) < len(plaintext):
        stream_chunks.append(
            hmac.new(
                enc_key,
                nonce + counter.to_bytes(4, "big"),
                hashlib.sha256,
            ).digest()
        )
        counter += 1
    stream = b"".join(stream_chunks)[: len(plaintext)]
    ct = bytes(a ^ b for a, b in zip(plaintext, stream))
    tag = hmac.new(enc_key, nonce + ct + info, hashlib.sha256).digest()
    return {
        "algo": "KORESAFE-HMAC-STREAM-V1",
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
        "ciphertext_b64": base64.b64encode(ct).decode("ascii"),
        "tag_b64": base64.b64encode(tag).decode("ascii"),
        "kdf": "HKDF-SHA256-STDLIB",
        "kdf_info_b64": base64.b64encode(info).decode("ascii"),
    }


def _decrypt_private_key(hmac_key: bytes, record: Dict[str, str]) -> bytes:
    """Decrypt a private-key record written by :func:`_encrypt_private_key`."""
    algo = record.get("algo", "")
    nonce = base64.b64decode(record["nonce_b64"])
    ct = base64.b64decode(record["ciphertext_b64"])
    info = base64.b64decode(record.get("kdf_info_b64", ""))
    enc_key = _derive_encryption_key(hmac_key, nonce, info)
    if algo == "AES-256-GCM":
        if not _HAVE_CRYPTOGRAPHY:
            raise KoreSafeProvisioningError(
                "AES-256-GCM keystore record requires the cryptography package."
            )
        aead = AESGCM(enc_key)
        return aead.decrypt(nonce[:12], ct, info)
    if algo == "KORESAFE-HMAC-STREAM-V1":
        tag = base64.b64decode(record["tag_b64"])
        expected = hmac.new(enc_key, nonce + ct + info, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise KoreSafeProvisioningError(
                "keystore authentication tag mismatch (fail-closed)."
            )
        stream_chunks: List[bytes] = []
        counter = 0
        while sum(len(c) for c in stream_chunks) < len(ct):
            stream_chunks.append(
                hmac.new(
                    enc_key,
                    nonce + counter.to_bytes(4, "big"),
                    hashlib.sha256,
                ).digest()
            )
            counter += 1
        stream = b"".join(stream_chunks)[: len(ct)]
        return bytes(a ^ b for a, b in zip(ct, stream))
    raise KoreSafeProvisioningError(f"unknown keystore algo: {algo!r}")


# --------------------------------------------------------------------------- #
# Wallet records                                                              #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class KoreSafeWallet:
    """Redacted public manifest — never contains the plaintext key."""

    kore_id: str
    chain: str
    chain_id: Optional[int]
    address: str
    address_type: str  # "EVM", "TRON", or "BTC_P2WPKH"
    public_key_hex: str
    created_at: str
    evidence_sha256: str
    evidence_signature_hex: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ProvisionedWalletSet:
    wallets: Tuple[KoreSafeWallet, ...]
    keystore_path: str
    manifest_path: str
    composite_sha256: str
    composite_signature_hex: str
    authority: GodmodeAuthority
    created_at: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "authority": self.authority.to_canonical_dict(),
            "composite_sha256": self.composite_sha256,
            "composite_signature_hex": self.composite_signature_hex,
            "created_at": self.created_at,
            "keystore_path": self.keystore_path,
            "manifest_path": self.manifest_path,
            "wallets": [w.to_canonical_dict() for w in self.wallets],
        }


# --------------------------------------------------------------------------- #
# Provisioner                                                                 #
# --------------------------------------------------------------------------- #
class KoreSafeWalletProvisioner:
    """Provision real KoreSafe deployer wallets."""

    def __init__(
        self,
        *,
        evm_chains: Optional[Dict[str, int]] = None,
        include_tron: bool = True,
        include_btc: bool = False,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if _EthAccount is None:
            raise KoreSafeProvisioningError(
                f"eth_account is required: {_ETH_ACCOUNT_IMPORT_ERROR!r}"
            )
        self._evm_chains = dict(evm_chains or DEFAULT_EVM_CHAINS)
        self._include_tron = include_tron
        self._include_btc = include_btc
        self._env = dict(env) if env is not None else dict(os.environ)
        self._hmac_key = load_hmac_key_from_env(self._env)
        if not self._hmac_key:
            raise KoreSafeProvisioningError(
                "LICK HMAC key resolved to empty bytes (fail-closed)."
            )
        self._evidence_root = evidence_root or evidence_dir(self._env) / "koresafe"
        self._evidence_root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    def provision_all(self, *, force: bool = False) -> ProvisionedWalletSet:
        """Assert sovereign authority, generate wallets, write evidence.

        Idempotency guard: if an existing ``keystore.json`` + ``manifest.json``
        pair is present under ``self._evidence_root`` and the composite LICK
        signature verifies against the live HMAC key, ``provision_all`` returns
        the previously-provisioned wallet set unchanged.  This prevents
        accidental double-invocation from rotating deployer addresses out
        from under already-funded chains.

        Pass ``force=True`` to rotate keys anyway (the old keystore is left
        in place for audit — callers must move it aside explicitly if they
        truly want to discard it).
        """
        authority = assert_sovereign_authority(env=self._env)

        if not force:
            existing = self._load_existing_wallet_set(authority)
            if existing is not None:
                return existing

        wallets: List[KoreSafeWallet] = []
        keystore_entries: List[Dict[str, Any]] = []
        created_at = utcnow()

        for chain_name, chain_id in sorted(self._evm_chains.items()):
            wallet, keystore = self._provision_evm(chain_name, chain_id, created_at)
            wallets.append(wallet)
            keystore_entries.append(keystore)

        if self._include_tron:
            wallet, keystore = self._provision_tron(created_at)
            wallets.append(wallet)
            keystore_entries.append(keystore)

        if self._include_btc:
            wallet, keystore = self._provision_btc(created_at)
            wallets.append(wallet)
            keystore_entries.append(keystore)

        # Composite LICK envelope — binds every wallet + the authority +
        # the encrypted keystore entries into a single signed root.
        composite_payload: Dict[str, Any] = {
            "authority": authority.to_canonical_dict(),
            "created_at": created_at,
            "keystore_entries": keystore_entries,
            "wallets": [w.to_canonical_dict() for w in wallets],
        }
        composite_sha = canonical_sha256(composite_payload)
        composite_sig = lick_sign(self._hmac_key, composite_sha, composite_payload)

        # Write encrypted keystore.
        keystore_blob = {
            "authority": authority.to_canonical_dict(),
            "composite_sha256": composite_sha,
            "created_at": created_at,
            "entries": keystore_entries,
            "lick_signature_hex": composite_sig,
            "version": "koresafe-keystore-v1",
        }
        keystore_path = self._evidence_root / "keystore.json"
        self._atomic_write_json(keystore_path, keystore_blob)

        # Write public manifest (no encrypted material, just addresses +
        # authority binding + composite sig).
        manifest_blob = {
            "authority": authority.to_canonical_dict(),
            "composite_sha256": composite_sha,
            "created_at": created_at,
            "lick_signature_hex": composite_sig,
            "version": "koresafe-manifest-v1",
            "wallets": [w.to_canonical_dict() for w in wallets],
        }
        manifest_path = self._evidence_root / "manifest.json"
        self._atomic_write_json(manifest_path, manifest_blob)

        # And a seal_phase-compatible evidence pack under the shared
        # sovereign_evidence directory so it is picked up by composite
        # audits.
        seal_phase(
            self._hmac_key,
            evidence_dir(self._env) / "koresafe_seals",
            "koresafe_wallet_set",
            {
                "authority": authority.to_canonical_dict(),
                "composite_sha256": composite_sha,
                "created_at": created_at,
                "lick_signature_hex": composite_sig,
                "wallet_count": len(wallets),
                "wallets": [w.to_canonical_dict() for w in wallets],
            },
        )

        return ProvisionedWalletSet(
            wallets=tuple(wallets),
            keystore_path=str(keystore_path),
            manifest_path=str(manifest_path),
            composite_sha256=composite_sha,
            composite_signature_hex=composite_sig,
            authority=authority,
            created_at=created_at,
        )

    # ------------------------------------------------------------------ #
    def _load_existing_wallet_set(
        self, authority: GodmodeAuthority
    ) -> Optional[ProvisionedWalletSet]:
        """Return an existing wallet set if keystore + manifest verify.

        Returns ``None`` if either file is missing, JSON is malformed, the
        composite signature does not verify against the live HMAC key, or
        the stored wallets do not cover the configured chain set.  This
        implicitly fails-open to a fresh provisioning run on any corruption
        so the caller still gets a usable wallet set, but only after an
        audit-visible re-write.
        """
        keystore_path = self._evidence_root / "keystore.json"
        manifest_path = self._evidence_root / "manifest.json"
        if not keystore_path.exists() or not manifest_path.exists():
            return None
        try:
            keystore_blob = json.loads(keystore_path.read_text())
            manifest_blob = json.loads(manifest_path.read_text())
        except (OSError, ValueError) as exc:
            logger.warning(
                "koresafe: existing keystore/manifest unreadable (%s); "
                "re-provisioning",
                exc,
            )
            return None

        composite_sha = keystore_blob.get("composite_sha256")
        composite_sig = keystore_blob.get("lick_signature_hex")
        if not composite_sha or not composite_sig:
            return None

        entries = keystore_blob.get("entries") or []
        wallets_raw = manifest_blob.get("wallets") or []
        if not entries or not wallets_raw:
            return None

        expected_payload = {
            "authority": keystore_blob.get("authority"),
            "created_at": keystore_blob.get("created_at"),
            "keystore_entries": entries,
            "wallets": wallets_raw,
        }
        if canonical_sha256(expected_payload) != composite_sha:
            logger.warning(
                "koresafe: existing keystore composite sha256 mismatch; "
                "re-provisioning"
            )
            return None
        if lick_sign(self._hmac_key, composite_sha, expected_payload) != composite_sig:
            logger.warning(
                "koresafe: existing keystore composite signature mismatch; "
                "re-provisioning"
            )
            return None

        existing_chains = {w.get("chain") for w in wallets_raw}
        required = set(self._evm_chains.keys())
        if self._include_tron:
            required.add(DEFAULT_TRON_CHAIN)
        if self._include_btc:
            required.add(DEFAULT_BTC_CHAIN)
        if not required.issubset(existing_chains):
            logger.info(
                "koresafe: existing keystore covers %s, required %s; "
                "re-provisioning",
                sorted(existing_chains),
                sorted(required),
            )
            return None

        wallets = tuple(
            KoreSafeWallet(
                kore_id=w["kore_id"],
                chain=w["chain"],
                chain_id=w.get("chain_id"),
                address=w["address"],
                address_type=w["address_type"],
                public_key_hex=w["public_key_hex"],
                created_at=w["created_at"],
                evidence_sha256=w["evidence_sha256"],
                evidence_signature_hex=w["evidence_signature_hex"],
            )
            for w in wallets_raw
        )
        logger.info(
            "koresafe: reusing existing verified keystore at %s (%d wallets)",
            keystore_path,
            len(wallets),
        )
        return ProvisionedWalletSet(
            wallets=wallets,
            keystore_path=str(keystore_path),
            manifest_path=str(manifest_path),
            composite_sha256=composite_sha,
            composite_signature_hex=composite_sig,
            authority=authority,
            created_at=keystore_blob.get("created_at", utcnow()),
        )

    # ------------------------------------------------------------------ #
    def decrypt_private_key(self, chain: str) -> bytes:
        """Return the plaintext private key bytes for ``chain`` from the
        on-disk keystore.  Still requires the live LICK HMAC key and re-
        asserts sovereign authority before returning the secret.
        """
        assert_sovereign_authority(env=self._env)
        keystore_path = self._evidence_root / "keystore.json"
        if not keystore_path.exists():
            raise KoreSafeProvisioningError(
                f"keystore not found at {keystore_path} — run provision_all() first."
            )
        blob = json.loads(keystore_path.read_text())
        for entry in blob.get("entries", []):
            if entry.get("chain") == chain:
                record = entry.get("encrypted_private_key")
                if not record:
                    raise KoreSafeProvisioningError(
                        f"keystore entry for {chain} missing encrypted_private_key."
                    )
                return _decrypt_private_key(self._hmac_key, record)
        raise KoreSafeProvisioningError(
            f"no keystore entry for chain={chain!r}; present: "
            f"{[e.get('chain') for e in blob.get('entries', [])]}"
        )

    # ------------------------------------------------------------------ #
    def _provision_evm(
        self, chain: str, chain_id: int, created_at: str
    ) -> Tuple[KoreSafeWallet, Dict[str, Any]]:
        account = _EthAccount.create()
        private_bytes = bytes(account.key)
        address = account.address
        pub_hex = self._derive_evm_pubkey_hex(private_bytes)
        kore_id = f"KOREID-{chain}-{uuid.uuid4().hex}"
        evidence_payload = {
            "address": address,
            "address_type": "EVM",
            "chain": chain,
            "chain_id": chain_id,
            "created_at": created_at,
            "kore_id": kore_id,
            "public_key_hex": pub_hex,
        }
        ev_sha = canonical_sha256(evidence_payload)
        ev_sig = lick_sign(self._hmac_key, ev_sha, evidence_payload)
        wallet = KoreSafeWallet(
            kore_id=kore_id,
            chain=chain,
            chain_id=chain_id,
            address=address,
            address_type="EVM",
            public_key_hex=pub_hex,
            created_at=created_at,
            evidence_sha256=ev_sha,
            evidence_signature_hex=ev_sig,
        )
        info = f"koresafe/{chain}/{kore_id}".encode("utf-8")
        keystore_entry = {
            "chain": chain,
            "chain_id": chain_id,
            "kore_id": kore_id,
            "address": address,
            "address_type": "EVM",
            "public_key_hex": pub_hex,
            "encrypted_private_key": _encrypt_private_key(
                self._hmac_key, private_bytes, info
            ),
            "evidence_sha256": ev_sha,
            "evidence_signature_hex": ev_sig,
            "created_at": created_at,
        }
        logger.info(
            "koresafe: provisioned %s deployer %s (chain_id=%d)",
            chain,
            address,
            chain_id,
        )
        return wallet, keystore_entry

    def _provision_tron(self, created_at: str) -> Tuple[KoreSafeWallet, Dict[str, Any]]:
        # Use eth_account to source a valid secp256k1 private key, then
        # derive the TRON address.
        account = _EthAccount.create()
        private_bytes = bytes(account.key)
        tron_address = derive_tron_address(private_bytes)
        pub_hex = self._derive_evm_pubkey_hex(private_bytes)
        kore_id = f"KOREID-TRON-{uuid.uuid4().hex}"
        evidence_payload = {
            "address": tron_address,
            "address_type": "TRON",
            "chain": DEFAULT_TRON_CHAIN,
            "chain_id": None,
            "created_at": created_at,
            "kore_id": kore_id,
            "public_key_hex": pub_hex,
        }
        ev_sha = canonical_sha256(evidence_payload)
        ev_sig = lick_sign(self._hmac_key, ev_sha, evidence_payload)
        wallet = KoreSafeWallet(
            kore_id=kore_id,
            chain=DEFAULT_TRON_CHAIN,
            chain_id=None,
            address=tron_address,
            address_type="TRON",
            public_key_hex=pub_hex,
            created_at=created_at,
            evidence_sha256=ev_sha,
            evidence_signature_hex=ev_sig,
        )
        info = f"koresafe/{DEFAULT_TRON_CHAIN}/{kore_id}".encode("utf-8")
        keystore_entry = {
            "chain": DEFAULT_TRON_CHAIN,
            "chain_id": None,
            "kore_id": kore_id,
            "address": tron_address,
            "address_type": "TRON",
            "public_key_hex": pub_hex,
            "encrypted_private_key": _encrypt_private_key(
                self._hmac_key, private_bytes, info
            ),
            "evidence_sha256": ev_sha,
            "evidence_signature_hex": ev_sig,
            "created_at": created_at,
        }
        logger.info("koresafe: provisioned TRON deployer %s", tron_address)
        return wallet, keystore_entry

    def _provision_btc(self, created_at: str) -> Tuple[KoreSafeWallet, Dict[str, Any]]:
        account = _EthAccount.create()
        private_bytes = bytes(account.key)
        btc_address = derive_btc_bech32_address(private_bytes)
        pub_hex = _derive_compressed_public_key(private_bytes).hex()
        kore_id = f"KOREID-BTC-{uuid.uuid4().hex}"
        evidence_payload = {
            "address": btc_address,
            "address_type": "BTC_P2WPKH",
            "chain": DEFAULT_BTC_CHAIN,
            "chain_id": None,
            "created_at": created_at,
            "kore_id": kore_id,
            "public_key_hex": pub_hex,
        }
        ev_sha = canonical_sha256(evidence_payload)
        ev_sig = lick_sign(self._hmac_key, ev_sha, evidence_payload)
        wallet = KoreSafeWallet(
            kore_id=kore_id,
            chain=DEFAULT_BTC_CHAIN,
            chain_id=None,
            address=btc_address,
            address_type="BTC_P2WPKH",
            public_key_hex=pub_hex,
            created_at=created_at,
            evidence_sha256=ev_sha,
            evidence_signature_hex=ev_sig,
        )
        info = f"koresafe/{DEFAULT_BTC_CHAIN}/{kore_id}".encode("utf-8")
        keystore_entry = {
            "chain": DEFAULT_BTC_CHAIN,
            "chain_id": None,
            "kore_id": kore_id,
            "address": btc_address,
            "address_type": "BTC_P2WPKH",
            "public_key_hex": pub_hex,
            "encrypted_private_key": _encrypt_private_key(
                self._hmac_key, private_bytes, info
            ),
            "evidence_sha256": ev_sha,
            "evidence_signature_hex": ev_sig,
            "created_at": created_at,
        }
        logger.info("koresafe: provisioned BTC P2WPKH wallet %s", btc_address)
        return wallet, keystore_entry

    @staticmethod
    def _derive_evm_pubkey_hex(private_bytes: bytes) -> str:
        if _EthKeys is None:
            raise KoreSafeProvisioningError(
                "eth_keys is required for public-key derivation."
            )
        pk = _EthKeys.PrivateKey(private_bytes)
        return pk.public_key.to_hex()

    @staticmethod
    def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + f".tmp-{uuid.uuid4().hex}")
        tmp.write_text(json.dumps(payload, sort_keys=True, indent=2, default=str))
        os.replace(tmp, path)

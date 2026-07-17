"""Tests for KoreSafe KBTC federation wallet provisioning."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from korenet_infrastructure.korebtc.korebtc_genesis_orchestrator import FederationQuorum
from korenet_infrastructure.koresafe.kbtc_federation_wallet import (
    KbtcKoresafeFederationProvisioner,
    derive_compressed_secp256k1_pubkey_hex,
    merge_federation_pubkeys,
)
from eth_account import Account


def _valid_env(tmp: Path) -> dict[str, str]:
    return {
        "LICK_HMAC_KEY": "0x" + "ab" * 32,
        "KORENET_SOVEREIGN_AUTHORITY": "ASSERTED",
        "KORENET_GODMODE_TOGGLE": "ON",
        "KORENET_MTLS_CLIENT_FINGERPRINT": "a" * 64,
        "KORENET_MTLS_ALLOWED_FINGERPRINTS": "a" * 64,
        "KORENET_JWT_SUPERADMIN_SUBJECT": "bryan@korenet.cloud",
        "KORENET_JWT_SUPERADMIN_ALLOWLIST": "bryan@korenet.cloud",
        "KORENET_QUANTUM_HANDSHAKE_NONCE": "n" * 32,
        "KORENET_SOVEREIGN_EVIDENCE_DIR": str(tmp),
    }


def test_merge_federation_pubkeys_requires_two() -> None:
    acct = Account.create()
    pk1 = derive_compressed_secp256k1_pubkey_hex(bytes(acct.key))
    acct2 = Account.create()
    pk2 = derive_compressed_secp256k1_pubkey_hex(bytes(acct2.key))
    csv, keys = merge_federation_pubkeys([pk1], pk2)
    assert len(keys) == 2
    assert pk1 in keys and pk2 in keys
    quorum = FederationQuorum.derive(
        [bytes.fromhex(k) for k in keys],
        2,
    )
    assert quorum.threshold == 2
    assert len(quorum.signet_challenge_hex) > 20


def test_provision_writes_evidence(tmp_path: Path) -> None:
    acct = Account.create()
    pk1 = derive_compressed_secp256k1_pubkey_hex(bytes(acct.key))
    env = _valid_env(tmp_path)
    os.environ.update(env)
    prov = KbtcKoresafeFederationProvisioner(env=env, evidence_root=tmp_path / "kbtc")
    result = prov.provision(existing_pubkeys=[pk1])
    assert len(result.federation_pubkeys) >= 2
    assert Path(result.keystore_path).is_file()
    assert Path(result.pairing_evidence_path).is_file()
    assert result.paired_vault_id == "VAULT_KOREBTC"

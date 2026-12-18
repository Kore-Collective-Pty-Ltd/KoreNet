"""Tests for :mod:`korenet_infrastructure.koresafe.wallet_provisioner`."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Dict

import pytest
from eth_account import Account

from korenet_infrastructure.koresafe.wallet_provisioner import (
    DEFAULT_EVM_CHAINS,
    DEFAULT_INSTITUTIONAL_EVM_CHAINS,
    KoreSafeProvisioningError,
    KoreSafeWallet,
    KoreSafeWalletProvisioner,
    ProvisionedWalletSet,
    derive_btc_bech32_address,
    derive_cosmos_bech32_address,
    derive_tron_address,
)


# --------------------------------------------------------------------------- #
def _valid_env(tmp: Path) -> Dict[str, str]:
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


@pytest.fixture
def tmp_evidence(tmp_path: Path) -> Path:
    return tmp_path


# --------------------------------------------------------------------------- #
# Happy-path tests                                                            #
# --------------------------------------------------------------------------- #
def test_provision_all_creates_one_wallet_per_chain(tmp_evidence: Path) -> None:
    env = _valid_env(tmp_evidence)
    p = KoreSafeWalletProvisioner(env=env)
    result = p.provision_all()

    assert isinstance(result, ProvisionedWalletSet)
    slugs = {w.chain for w in result.wallets}
    expected = set(DEFAULT_EVM_CHAINS.keys()) | {"TRON"}
    assert slugs == expected
    for w in result.wallets:
        if w.chain == "TRON":
            assert w.address_type == "TRON"
            assert w.address.startswith("T") and len(w.address) == 34
        else:
            assert w.address_type == "EVM"
            assert w.address.startswith("0x") and len(w.address) == 42
        assert len(w.public_key_hex) > 0


def test_provisioned_manifest_and_keystore_files_written(
    tmp_evidence: Path,
) -> None:
    env = _valid_env(tmp_evidence)
    p = KoreSafeWalletProvisioner(env=env)
    result = p.provision_all()
    assert Path(result.manifest_path).exists()
    assert Path(result.keystore_path).exists()
    assert result.composite_sha256 and len(result.composite_sha256) == 64
    assert result.composite_signature_hex and len(result.composite_signature_hex) == 64

    manifest = json.loads(Path(result.manifest_path).read_text())
    # Manifest should NOT contain any plaintext private key.
    manifest_text = json.dumps(manifest)
    assert "private_key" not in manifest_text
    assert "priv_key" not in manifest_text

    keystore = json.loads(Path(result.keystore_path).read_text())
    # Keystore payload contains encrypted_private_key records per chain,
    # never plaintext.
    ks_text = json.dumps(keystore)
    assert "encrypted_private_key" in ks_text


def test_private_key_roundtrip_decrypts_to_signing_key(
    tmp_evidence: Path,
) -> None:
    env = _valid_env(tmp_evidence)
    p = KoreSafeWalletProvisioner(env=env, include_tron=False)
    result = p.provision_all()
    for wallet in result.wallets:
        pk = p.decrypt_private_key(wallet.chain)
        assert isinstance(pk, bytes) and len(pk) == 32
        recovered = Account.from_key(pk)
        assert recovered.address == wallet.address


def test_tron_address_derivation_is_deterministic() -> None:
    pk = bytes.fromhex(
        "4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318"
    )
    addr1 = derive_tron_address(pk)
    addr2 = derive_tron_address(pk)
    assert addr1 == addr2
    assert addr1.startswith("T")
    assert len(addr1) == 34


def test_institutional_wallet_set_covers_tron_eth_korechain_btc(
    tmp_evidence: Path,
) -> None:
    env = _valid_env(tmp_evidence)
    p = KoreSafeWalletProvisioner(
        evm_chains=DEFAULT_INSTITUTIONAL_EVM_CHAINS,
        include_btc=True,
        env=env,
    )
    result = p.provision_all()

    wallets_by_chain = {w.chain: w for w in result.wallets}
    assert set(wallets_by_chain) == {"BTC", "ETH", "KORECHAIN", "TRON"}
    assert wallets_by_chain["BTC"].address.startswith("bc1q")
    assert wallets_by_chain["BTC"].address_type == "BTC_P2WPKH"
    assert wallets_by_chain["KORECHAIN"].chain_id == 7777
    assert wallets_by_chain["KORECHAIN"].address.startswith("0x")

    manifest_text = Path(result.manifest_path).read_text()
    assert "encrypted_private_key" not in manifest_text
    assert "ciphertext_b64" not in manifest_text


def test_btc_bech32_derivation_is_deterministic() -> None:
    pk = bytes.fromhex(
        "4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318"
    )
    addr1 = derive_btc_bech32_address(pk)
    addr2 = derive_btc_bech32_address(pk)
    assert addr1 == addr2
    assert addr1.startswith("bc1q")
    assert len(addr1) == 42


def test_cosmos_bech32_derivation_for_amitis_is_deterministic() -> None:
    pk = bytes.fromhex(
        "4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318"
    )
    addr1 = derive_cosmos_bech32_address(pk, hrp="amitis")
    addr2 = derive_cosmos_bech32_address(pk, hrp="amitis")
    assert addr1 == addr2
    assert addr1.startswith("amitis1")
    assert len(addr1) == 45
    assert addr1 == "amitis1nduq8yy8h4nr7g9vuuglzklqatmaquq98zgj4d"


# --------------------------------------------------------------------------- #
# Fail-closed tests                                                           #
# --------------------------------------------------------------------------- #
def test_missing_lick_key_raises(tmp_evidence: Path) -> None:
    from korenet_infrastructure.sovereign._evidence import SovereignEvidenceError

    env = _valid_env(tmp_evidence)
    env.pop("LICK_HMAC_KEY")
    with pytest.raises((KoreSafeProvisioningError, SovereignEvidenceError)):
        KoreSafeWalletProvisioner(env=env)


def test_empty_lick_key_raises(tmp_evidence: Path) -> None:
    from korenet_infrastructure.sovereign._evidence import SovereignEvidenceError

    env = _valid_env(tmp_evidence)
    env["LICK_HMAC_KEY"] = "0x"
    with pytest.raises((KoreSafeProvisioningError, SovereignEvidenceError)):
        KoreSafeWalletProvisioner(env=env)


def test_missing_sovereign_authority_leg_raises(tmp_evidence: Path) -> None:
    env = _valid_env(tmp_evidence)
    env.pop("KORENET_MTLS_CLIENT_FINGERPRINT")
    p = KoreSafeWalletProvisioner(env=env)
    with pytest.raises(Exception):
        p.provision_all()


def test_godmode_toggle_off_raises(tmp_evidence: Path) -> None:
    env = _valid_env(tmp_evidence)
    env["KORENET_GODMODE_TOGGLE"] = "OFF"
    p = KoreSafeWalletProvisioner(env=env)
    with pytest.raises(Exception):
        p.provision_all()

"""Self-contained tests for the federation signer.

Covers signing/recovery correctness, distinct-signer dedup + ascending sort,
digest validation, fail-closed config, and (when fastapi testclient is
available) the HTTP /sign contract + bearer auth.
"""
from __future__ import annotations

import os

import pytest
from eth_account import Account

from korebridge_federation_signer import signer as signing
from korebridge_federation_signer.config import ConfigError, SignerConfig


# Deterministic test keys (NOT for any real use).
KEY_A = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"
KEY_B = "0x8b3a350cf5c34c9194ca85829a2df0ec3153be0318b5e2d3348e872092edffba"
KEY_C = "0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6"


def _digest(seed: bytes = b"korebridge") -> bytes:
    from eth_utils import keccak

    return keccak(seed)


def test_sign_and_recover_roundtrip():
    digest = _digest()
    signed = signing.sign_with_keys(digest, [KEY_A, KEY_B, KEY_C])
    assert len(signed) == 3
    for entry in signed:
        recovered = signing.recover_signer(
            digest, bytes.fromhex(entry["signature"][2:])
        )
        assert recovered == entry["signer"]


def test_signatures_sorted_ascending_by_signer():
    digest = _digest()
    signed = signing.sign_with_keys(digest, [KEY_C, KEY_A, KEY_B])
    signers = [int(s["signer"], 16) for s in signed]
    assert signers == sorted(signers)


def test_dedup_by_signer_removes_duplicates():
    digest = _digest()
    one = signing.sign_with_keys(digest, [KEY_A])[0]["signature"]
    distinct = signing.dedup_by_signer(digest, [one, one, one])
    assert len(distinct) == 1
    assert distinct[0]["signer"] == Account.from_key(KEY_A).address


def test_digest_must_be_32_bytes():
    with pytest.raises(ValueError):
        signing.parse_digest("0x1234")
    with pytest.raises(ValueError):
        signing.sign_with_keys(b"\x00" * 31, [KEY_A])


def test_config_fail_closed_without_threshold(monkeypatch):
    for var in (
        "FEDERATION_THRESHOLD",
        "FEDERATION_SIGNER_KEYS",
        "FEDERATION_SIGNER_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("FEDERATION_SIGNER_MODE", "keys")
    monkeypatch.setenv("FEDERATION_SIGNER_AUTH_DISABLED", "true")
    with pytest.raises(ConfigError):
        SignerConfig.from_env()


def test_config_fail_closed_requires_auth_token(monkeypatch):
    monkeypatch.setenv("FEDERATION_SIGNER_MODE", "keys")
    monkeypatch.setenv("FEDERATION_THRESHOLD", "1")
    monkeypatch.setenv("FEDERATION_SIGNER_KEYS", KEY_A)
    monkeypatch.delenv("FEDERATION_SIGNER_TOKEN", raising=False)
    monkeypatch.delenv("FEDERATION_SIGNER_AUTH_DISABLED", raising=False)
    with pytest.raises(ConfigError):
        SignerConfig.from_env()


def test_config_keys_mode_ok(monkeypatch):
    monkeypatch.setenv("FEDERATION_SIGNER_MODE", "keys")
    monkeypatch.setenv("FEDERATION_THRESHOLD", "2")
    monkeypatch.setenv("FEDERATION_SIGNER_KEYS", f"{KEY_A},{KEY_B},{KEY_C}")
    monkeypatch.setenv("FEDERATION_SIGNER_TOKEN", "secret-token")
    cfg = SignerConfig.from_env()
    assert cfg.threshold == 2
    assert len(cfg.signer_keys) == 3
    assert cfg.require_auth is True


def test_http_sign_contract_and_auth(monkeypatch):
    testclient = pytest.importorskip("fastapi.testclient")
    from korebridge_federation_signer.app import create_app

    cfg = SignerConfig(
        mode="keys",
        threshold=2,
        host="127.0.0.1",
        port=8088,
        signer_keys=[KEY_A, KEY_B, KEY_C],
        auth_token="secret-token",
        require_auth=True,
    )
    client = testclient.TestClient(create_app(cfg))

    digest_hex = "0x" + _digest().hex()

    # Missing/incorrect auth -> 401
    r = client.post("/sign", json={"digest": digest_hex})
    assert r.status_code == 401

    # Correct auth -> >= threshold sigs, sorted, recoverable
    r = client.post(
        "/sign",
        json={"digest": digest_hex},
        headers={"Authorization": "Bearer secret-token"},
    )
    assert r.status_code == 200
    payload = r.json()
    assert len(payload["signatures"]) >= 2
    assert payload["threshold"] == 2
    signers = [int(s, 16) for s in payload["signers"]]
    assert signers == sorted(signers)

    # Bad digest -> 400
    r = client.post(
        "/sign",
        json={"digest": "0xdeadbeef"},
        headers={"Authorization": "Bearer secret-token"},
    )
    assert r.status_code == 400

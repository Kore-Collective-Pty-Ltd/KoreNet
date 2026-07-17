#!/usr/bin/env python3
"""Tests for the trusted-authority register library and RS256 signing core."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import approval_signing as sig  # noqa: E402
from trusted_authority_registry import (  # noqa: E402
    Classification,
    RegistryError,
    RegistryLibrary,
    TrustedAuthorityEntry,
)


@pytest.fixture(scope="module")
def keypair() -> tuple[str, str]:
    # 2048 keeps the test fast; the tool defaults to 4096 in production.
    return sig.generate_rsa_keypair(2048)


def _entry(public_pem: str, **overrides) -> TrustedAuthorityEntry:
    base = dict(
        authorityId="bryan-sovereign-approver",
        enabled=True,
        roles=["sovereign-approver"],
        sourceChannels=["https://approvals.korenet.cloud"],
        publicKeyPem=public_pem,
        classification=Classification("sovereign", "production", "critical", "global"),
        description="Primary sovereign approver",
        tags=["sovereign", "go-live"],
    )
    base.update(overrides)
    return TrustedAuthorityEntry(**base)


# --------------------------------------------------------------------------- #
# Signing core
# --------------------------------------------------------------------------- #
def test_canonical_json_sorts_keys_and_matches_executor_shape():
    got = sig.canonical_json({"b": 1, "a": "x", "c": True})
    assert got == '{"a":"x","b":1,"c":true}'


def test_hash_parameters_is_stable_and_order_independent():
    a = sig.hash_parameters({"x": 1, "y": [1, 2, {"z": "q"}]})
    b = sig.hash_parameters({"y": [1, 2, {"z": "q"}], "x": 1})
    assert a == b
    assert sig.SHA256_HEX_PATTERN.match(a)


def test_sign_and_verify_round_trip(keypair):
    private_pem, public_pem = keypair
    env = sig.build_signed_envelope(
        private_key_pem=private_pem,
        authority_id="bryan-sovereign-approver",
        authority_role="sovereign-approver",
        source_channel="https://approvals.korenet.cloud",
        runbook_id="RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03",
        parameters={"execute": True, "images": ["a", "b"]},
    )
    d = env.to_dict()
    assert d["version"] == 1 and d["algorithm"] == "RS256"
    assert sig.NONCE_PATTERN.match(d["nonce"])
    assert d["issuedAt"].endswith("Z") and d["expiresAt"].endswith("Z")
    assert sig.verify_envelope(d, public_pem) is True


def test_verify_fails_when_parameter_hash_tampered(keypair):
    private_pem, public_pem = keypair
    env = sig.build_signed_envelope(
        private_key_pem=private_pem,
        authority_id="a-1234567890",
        authority_role="ops-approver",
        source_channel="https://approvals.korenet.cloud",
        runbook_id="RB-X",
        parameters={"a": 1},
    ).to_dict()
    env["parametersSha256"] = "0" * 64
    assert sig.verify_envelope(env, public_pem) is False


def test_pandora_channel_rejected(keypair):
    private_pem, _ = keypair
    with pytest.raises(sig.ApprovalSigningError):
        sig.build_signed_envelope(
            private_key_pem=private_pem,
            authority_id="a",
            authority_role="r",
            source_channel="pandora",
            runbook_id="RB-X",
            parameters={},
        )


def test_lifetime_capped_at_five_minutes(keypair):
    private_pem, _ = keypair
    with pytest.raises(sig.ApprovalSigningError):
        sig.build_signed_envelope(
            private_key_pem=private_pem,
            authority_id="a",
            authority_role="r",
            source_channel="https://approvals.korenet.cloud",
            runbook_id="RB-X",
            parameters={},
            lifetime_seconds=301,
        )


def test_non_rsa_public_key_rejected():
    with pytest.raises(sig.ApprovalSigningError):
        sig.load_rsa_public_key(
            "-----BEGIN PUBLIC KEY-----\nnotarealkey\n-----END PUBLIC KEY-----\n"
        )


# --------------------------------------------------------------------------- #
# Registry library
# --------------------------------------------------------------------------- #
def test_add_list_and_build_registry(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    lib.add(_entry(public_pem), actor="tester")

    entries = lib.load()
    assert "bryan-sovereign-approver" in entries
    entry = entries["bryan-sovereign-approver"]
    assert entry.fingerprint.startswith("sha256:")
    assert entry.auditTrail and entry.auditTrail[-1]["action"] == "created"

    registry = lib.build_registry(environment="production")
    assert len(registry) == 1
    keys = set(registry[0].keys())
    # Exactly the six executor fields — no catalogue metadata leaks into registry-json.
    assert keys == {
        "authorityId",
        "enabled",
        "roles",
        "sourceChannels",
        "algorithms",
        "publicKeyPem",
    }
    assert registry[0]["algorithms"] == ["RS256"]

    catalogue = json.loads((tmp_path / "library" / "catalogue.json").read_text())
    assert catalogue["count"] == 1
    assert catalogue["classifications"]["tier"]["sovereign"] == 1


def test_duplicate_authority_rejected_without_overwrite(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    lib.add(_entry(public_pem), actor="tester")
    with pytest.raises(RegistryError):
        lib.add(_entry(public_pem), actor="tester")
    # overwrite path keeps createdAt/createdBy and records an update.
    lib.add(_entry(public_pem, description="changed"), actor="tester2", overwrite=True)
    entry = lib.load()["bryan-sovereign-approver"]
    assert entry.description == "changed"
    assert entry.createdBy == "tester"
    assert entry.auditTrail[-1]["action"] == "updated"


def test_disabled_excluded_from_build_but_included_when_requested(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    lib.add(_entry(public_pem, enabled=False), actor="tester")
    with pytest.raises(RegistryError):
        lib.build_registry()  # nothing enabled -> non-empty invariant fails closed
    reg = lib.build_registry(include_disabled=True)
    assert len(reg) == 1


def test_invalid_classification_rejected(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    bad = _entry(
        public_pem, classification=Classification("emperor", "production", "critical")
    )
    with pytest.raises(RegistryError):
        lib.add(bad, actor="tester")


def test_algorithms_must_be_exactly_rs256(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    bad = _entry(public_pem, algorithms=["RS256", "RS512"])
    with pytest.raises(RegistryError):
        lib.add(bad, actor="tester")


def test_enable_disable_updates_audit_trail(tmp_path, keypair):
    _, public_pem = keypair
    lib = RegistryLibrary(tmp_path / "library")
    lib.add(_entry(public_pem), actor="tester")
    lib.set_enabled("bryan-sovereign-approver", False, actor="ops")
    entry = lib.load()["bryan-sovereign-approver"]
    assert entry.enabled is False
    assert entry.auditTrail[-1]["action"] == "disabled"

#!/usr/bin/env python3
"""Tests for evaluate_envelope() and the `verify` CLI subcommand (read-only gate)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import approval_signing as sig  # noqa: E402
import trusted_authority_registry as tar  # noqa: E402
from trusted_authority_registry import (  # noqa: E402
    Classification,
    RegistryLibrary,
    TrustedAuthorityEntry,
)

AUTHORITY_ID = "ops-approver-01"
ROLE = "ops-approver"
CHANNEL = "https://approvals.korenet.cloud"
RUNBOOK = "RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03"


@pytest.fixture(scope="module")
def keypair() -> tuple[str, str]:
    return sig.generate_rsa_keypair(2048)


def _sign(private_pem: str, **overrides):
    kwargs = dict(
        private_key_pem=private_pem,
        authority_id=AUTHORITY_ID,
        authority_role=ROLE,
        source_channel=CHANNEL,
        runbook_id=RUNBOOK,
        parameters={"execute": True},
    )
    kwargs.update(overrides)
    return sig.build_signed_envelope(**kwargs)


def _seed(
    lib: RegistryLibrary, public_pem: str, *, enabled: bool = True, roles=None
) -> None:
    lib.add(
        TrustedAuthorityEntry(
            authorityId=AUTHORITY_ID,
            enabled=enabled,
            roles=roles or [ROLE],
            sourceChannels=[CHANNEL],
            publicKeyPem=public_pem,
            classification=Classification(
                "operational", "production", "high", "global"
            ),
            description="Ops approver",
            tags=["go-live"],
        ),
        actor="tester",
    )


# --------------------------------------------------------------------------- #
# evaluate_envelope
# --------------------------------------------------------------------------- #
def test_evaluate_valid_envelope(keypair):
    private_pem, public_pem = keypair
    env = _sign(private_pem).to_dict()
    allowed, reason = sig.evaluate_envelope(
        env, public_pem, parameters={"execute": True}, runbook_id=RUNBOOK
    )
    assert allowed is True and reason == "OK"


def test_evaluate_rejects_parameter_mismatch(keypair):
    private_pem, public_pem = keypair
    env = _sign(private_pem).to_dict()
    allowed, reason = sig.evaluate_envelope(
        env, public_pem, parameters={"execute": False}
    )
    assert allowed is False and "PARAMETERS_MISMATCH" in reason


def test_evaluate_rejects_context_mismatch(keypair):
    private_pem, public_pem = keypair
    env = _sign(private_pem).to_dict()
    allowed, reason = sig.evaluate_envelope(env, public_pem, runbook_id="RB-OTHER")
    assert allowed is False and "CONTEXT_MISMATCH" in reason


def test_evaluate_rejects_expired(keypair):
    private_pem, public_pem = keypair
    past = datetime.now(timezone.utc) - timedelta(minutes=10)
    env = _sign(private_pem, issued_at=past, lifetime_seconds=300).to_dict()
    allowed, reason = sig.evaluate_envelope(env, public_pem)
    assert allowed is False and "EXPIRED_OR_NOT_YET_VALID" in reason


def test_evaluate_rejects_wrong_public_key(keypair):
    private_pem, _ = keypair
    _, other_public = sig.generate_rsa_keypair(2048)
    env = _sign(private_pem).to_dict()
    allowed, reason = sig.evaluate_envelope(env, other_public)
    assert allowed is False and reason == "APPROVAL_SIGNATURE_INVALID"


def test_evaluate_rejects_malformed(keypair):
    private_pem, public_pem = keypair
    env = _sign(private_pem).to_dict()
    del env["nonce"]
    allowed, reason = sig.evaluate_envelope(env, public_pem)
    assert allowed is False and reason.startswith("APPROVAL_MALFORMED")


# --------------------------------------------------------------------------- #
# verify CLI
# --------------------------------------------------------------------------- #
def _write_envelope(tmp_path, envelope) -> Path:
    path = tmp_path / "envelope.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    return path


def test_verify_cli_accepts_valid(tmp_path, keypair):
    private_pem, public_pem = keypair
    lib_dir = tmp_path / "library"
    _seed(RegistryLibrary(lib_dir), public_pem)
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    params_path = tmp_path / "params.json"
    params_path.write_text(json.dumps({"execute": True}), encoding="utf-8")

    rc = tar.main(
        [
            "--library",
            str(lib_dir),
            "verify",
            "--envelope-file",
            str(env_path),
            "--parameters-file",
            str(params_path),
            "--runbook-id",
            RUNBOOK,
        ]
    )
    assert rc == 0


def test_verify_cli_denies_disabled_authority(tmp_path, keypair):
    private_pem, public_pem = keypair
    lib_dir = tmp_path / "library"
    _seed(RegistryLibrary(lib_dir), public_pem, enabled=False)
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        ["--library", str(lib_dir), "verify", "--envelope-file", str(env_path)]
    )
    assert rc == 2


def test_verify_cli_denies_role_not_granted(tmp_path, keypair):
    private_pem, public_pem = keypair
    lib_dir = tmp_path / "library"
    _seed(RegistryLibrary(lib_dir), public_pem, roles=["some-other-role"])
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        ["--library", str(lib_dir), "verify", "--envelope-file", str(env_path)]
    )
    assert rc == 2


def test_verify_cli_denies_unknown_authority(tmp_path, keypair):
    private_pem, _ = keypair
    lib_dir = tmp_path / "library"
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        ["--library", str(lib_dir), "verify", "--envelope-file", str(env_path)]
    )
    assert rc == 2


def test_verify_cli_denies_parameter_mismatch(tmp_path, keypair):
    private_pem, public_pem = keypair
    lib_dir = tmp_path / "library"
    _seed(RegistryLibrary(lib_dir), public_pem)
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    params_path = tmp_path / "params.json"
    params_path.write_text(json.dumps({"execute": False}), encoding="utf-8")
    rc = tar.main(
        [
            "--library",
            str(lib_dir),
            "verify",
            "--envelope-file",
            str(env_path),
            "--parameters-file",
            str(params_path),
        ]
    )
    assert rc == 2


# --------------------------------------------------------------------------- #
# verify CLI — --registry-file mode (no library; for CI on an exported registry)
# --------------------------------------------------------------------------- #
def test_verify_registry_file_accepts_valid(tmp_path, keypair):
    private_pem, public_pem = keypair
    lib_dir = tmp_path / "library"
    lib = RegistryLibrary(lib_dir)
    _seed(lib, public_pem)
    registry_path = tmp_path / "registry-json.json"
    registry_path.write_text(json.dumps(lib.build_registry()), encoding="utf-8")

    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        [
            "verify",
            "--registry-file",
            str(registry_path),
            "--envelope-file",
            str(env_path),
            "--runbook-id",
            RUNBOOK,
        ]
    )
    assert rc == 0


def test_verify_registry_file_denies_unknown_authority(tmp_path, keypair):
    private_pem, public_pem = keypair
    registry_path = tmp_path / "registry-json.json"
    registry_path.write_text(
        json.dumps(
            [
                {
                    "authorityId": "someone-else",
                    "enabled": True,
                    "roles": [ROLE],
                    "sourceChannels": [CHANNEL],
                    "algorithms": ["RS256"],
                    "publicKeyPem": public_pem,
                }
            ]
        ),
        encoding="utf-8",
    )
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        [
            "verify",
            "--registry-file",
            str(registry_path),
            "--envelope-file",
            str(env_path),
        ]
    )
    assert rc == 2


def test_verify_registry_file_denies_disabled(tmp_path, keypair):
    private_pem, public_pem = keypair
    registry_path = tmp_path / "registry-json.json"
    registry_path.write_text(
        json.dumps(
            [
                {
                    "authorityId": AUTHORITY_ID,
                    "enabled": False,
                    "roles": [ROLE],
                    "sourceChannels": [CHANNEL],
                    "algorithms": ["RS256"],
                    "publicKeyPem": public_pem,
                }
            ]
        ),
        encoding="utf-8",
    )
    env_path = _write_envelope(tmp_path, _sign(private_pem).to_dict())
    rc = tar.main(
        [
            "verify",
            "--registry-file",
            str(registry_path),
            "--envelope-file",
            str(env_path),
        ]
    )
    assert rc == 2

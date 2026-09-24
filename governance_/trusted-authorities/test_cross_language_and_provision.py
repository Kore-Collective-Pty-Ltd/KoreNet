#!/usr/bin/env python3
"""Cross-language (executor TS) signature acceptance + provision-bundle tests."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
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

EXECUTOR_DIST = (
    HERE.parent.parent / "Tools" / "runbook-executor" / "dist" / "approvalEnvelope.js"
)
CROSSCHECK_JS = HERE / "crosscheck_executor.js"


@pytest.fixture(scope="module")
def keypair() -> tuple[str, str]:
    return sig.generate_rsa_keypair(2048)


def _seed_entry(lib: RegistryLibrary, public_pem: str) -> None:
    lib.add(
        TrustedAuthorityEntry(
            authorityId="ops-approver-01",
            enabled=True,
            roles=["ops-approver"],
            sourceChannels=["https://approvals.korenet.cloud"],
            publicKeyPem=public_pem,
            classification=Classification(
                "operational", "production", "high", "global"
            ),
            description="Ops approver",
            tags=["go-live"],
        ),
        actor="tester",
    )


def test_provision_bundle_is_written_and_gated(tmp_path, keypair):
    _, public_pem = keypair
    lib_dir = tmp_path / "library"
    _seed_entry(RegistryLibrary(lib_dir), public_pem)
    out_dir = tmp_path / "bundle"

    rc = tar.main(["--library", str(lib_dir), "provision", "--out-dir", str(out_dir)])
    assert rc == 0

    registry = json.loads((out_dir / "registry-json.json").read_text())
    assert len(registry) == 1
    assert set(registry[0]) == {
        "authorityId",
        "enabled",
        "roles",
        "sourceChannels",
        "algorithms",
        "publicKeyPem",
    }

    ps1 = (out_dir / "provision.ps1").read_text()
    sh = (out_dir / "provision.sh").read_text()
    for script in (ps1, sh):
        assert "koreconfigsa" in script
        assert "KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON" in script
        assert "mcp-runbook-executor" in script
    # Gated: dry-run unless explicitly confirmed.
    assert "-Confirm" in ps1
    assert "--confirm" in sh


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.skipif(
    not EXECUTOR_DIST.exists(), reason="runbook-executor dist not built"
)
def test_executor_ts_accepts_python_signature(tmp_path, keypair):
    private_pem, public_pem = keypair
    parameters = {
        "execute": True,
        "images": ["mcp/a@sha256:1", "mcp/b@sha256:2"],
        "nested": {"z": 1, "a": [1, 2]},
    }
    envelope = sig.build_signed_envelope(
        private_key_pem=private_pem,
        authority_id="ops-approver-01",
        authority_role="ops-approver",
        source_channel="https://approvals.korenet.cloud",
        runbook_id="RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03",
        parameters=parameters,
    )
    input_path = tmp_path / "crosscheck-input.json"
    input_path.write_text(
        json.dumps(
            {
                "envelope": envelope.to_dict(),
                "publicKeyPem": public_pem,
                "parameters": parameters,
            }
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        ["node", str(CROSSCHECK_JS), str(input_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"stdout={result.stdout} stderr={result.stderr}"
    assert "PASS" in result.stdout

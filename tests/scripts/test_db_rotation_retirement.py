"""Offline database rotation retirement regression; never access a cloud CLI."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rotate-migrate-korenet-secrets.ps1"
REFUSAL = "FAIL-CLOSED: database rotation requires"


def test_retired_rotation_is_refused_before_cloud_functions():
    source = SCRIPT.read_text(encoding="utf-8")
    assert REFUSAL in source
    assert source.index(REFUSAL) < source.index("function Get-SecretKeyNames")
    assert "POSTGRES_PASSWORD" not in source, "prohibited retired key alias"
    assert "postgres-password" not in source


def test_database_rotation_exits_without_cloud_cli(tmp_path):
    pwsh = shutil.which("pwsh")
    if pwsh is None:
        pytest.skip("PowerShell unavailable; static guard test remains required")
    env = dict(os.environ, PATH=str(tmp_path))
    outcome = subprocess.run(
        [
            pwsh,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(SCRIPT),
            "-Phase",
            "rotate",
            "-RotateCategory",
            "database",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert outcome.returncode != 0
    assert REFUSAL in outcome.stderr

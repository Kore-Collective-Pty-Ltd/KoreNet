"""Exercise only the bootstrap registry validator, never its deployment body."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

BOOTSTRAP = (
    Path(__file__).resolve().parents[1] / "Scripts" / "Deploy-Phase0RunbookExecutor.ps1"
)
VALIDATE = r"""
param([string]$BootstrapPath, [string]$RegistryPath)
$ErrorActionPreference = 'Stop'
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $BootstrapPath, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Bootstrap script has parse errors' }
$validators = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
    $node.Name -eq 'Test-TrustedAuthorityRegistry'
}, $false))
if ($validators.Count -ne 1) { throw 'Expected exactly one registry validator' }
& $validators[0].Body.GetScriptBlock() -Path $RegistryPath
"""


@pytest.fixture(scope="module")
def pwsh():
    executable = shutil.which("pwsh")
    if executable is None:
        pytest.skip("PowerShell 7 is required for bootstrap serialization tests")
    return executable


@pytest.fixture(scope="module")
def authority(pwsh):
    result = subprocess.run(
        [
            pwsh,
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "$rsa = [System.Security.Cryptography.RSA]::Create(2048); "
            "try { $rsa.ExportSubjectPublicKeyInfoPem() } finally { $rsa.Dispose() }",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return {
        "authorityId": "offline-authority",
        "enabled": True,
        "roles": ["offline-role"],
        "sourceChannels": ["offline-channel"],
        "algorithms": ["RS256"],
        "publicKeyPem": result.stdout.strip(),
    }


def validate(pwsh, tmp_path, registry):
    runner = tmp_path / "validate.ps1"
    runner.write_text(VALIDATE, encoding="utf-8")
    registry_path = tmp_path / "registry.json"
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    return subprocess.run(
        [
            pwsh,
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(runner),
            str(BOOTSTRAP),
            str(registry_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("count", [1, 2], ids=["singleton", "multiple"])
def test_registry_round_trip_preserves_array_and_fields(
    pwsh, authority, tmp_path, count
):
    registry = [
        dict(authority, authorityId=f"offline-authority-{index}")
        for index in range(count)
    ]
    result = validate(pwsh, tmp_path, registry)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == registry


@pytest.mark.parametrize("invalid", [None, [], {}], ids=["null", "empty", "object"])
def test_registry_rejects_invalid_root(pwsh, tmp_path, invalid):
    result = validate(pwsh, tmp_path, invalid)
    assert result.returncode != 0
    assert "JSON array" in result.stderr


def test_registry_rejects_bare_authority(pwsh, authority, tmp_path):
    result = validate(pwsh, tmp_path, authority)
    assert result.returncode != 0
    assert "Registry must be a JSON array" in result.stderr


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("algorithms", ["HS256"], "must contain only 'RS256'"),
        ("publicKeyPem", "-----BEGIN PRIVATE KEY-----", "contains a PRIVATE KEY"),
    ],
    ids=["algorithm", "private-key-marker"],
)
def test_registry_retains_rejection_guards(
    pwsh, authority, tmp_path, field, value, message
):
    result = validate(pwsh, tmp_path, [dict(authority, **{field: value})])
    assert result.returncode != 0
    assert message in result.stderr

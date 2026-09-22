import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _pwsh():
    executable = shutil.which("pwsh")
    assert executable, "PowerShell is required for verification-suite regressions"
    return executable


@pytest.mark.parametrize(
    "status,expected",
    [
        (None, "FAIL"),
        ({}, "FAIL"),
        ({"loadBalancer": {}}, "FAIL"),
        ({"loadBalancer": {"ingress": None}}, "FAIL"),
        ({"loadBalancer": {"ingress": []}}, "FAIL"),
        ({"loadBalancer": {"ingress": [{"ip": "192.0.2.1"}]}}, "PASS"),
        ({"loadBalancer": {"ingress": [{"hostname": "unit-test.invalid"}]}}, "PASS"),
    ],
)
def test_publication_handles_unassigned_ingress_addresses(tmp_path, status, expected):
    ingress = {
        "metadata": {"namespace": "test", "name": "portal"},
        "spec": {"rules": [{"host": "unit-test.invalid"}]},
    }
    if status is not None:
        ingress["status"] = status
    fixture = tmp_path / "ingresses.json"
    fixture.write_text(json.dumps({"items": [ingress]}), encoding="utf-8")
    script = r"""
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:VERIFY_TEST_SCRIPT, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'Script parse failed' }
$map = $ast.Find({ param($node)
    if ($node -isnot [System.Management.Automation.Language.HashtableAst]) { return $false }
    return @($node.KeyValuePairs | Where-Object { $_.Item1 -is [System.Management.Automation.Language.StringConstantExpressionAst] -and $_.Item1.Value -eq 'publication-verification' }).Count -gt 0
}, $true)
$entry = @($map.KeyValuePairs | Where-Object { $_.Item1.Value -eq 'publication-verification' })[0]
$block = $entry.Item2.Find({ param($node) $node -is [System.Management.Automation.Language.ScriptBlockExpressionAst] }, $true).ScriptBlock.GetScriptBlock()
function kubectl {
    if (($args -join ' ') -ne 'get ingress -A -o json') { throw 'Unexpected command' }
    Get-Content $env:VERIFY_TEST_FIXTURE -Raw
}
& $block | ConvertTo-Json -Depth 10 -Compress
"""
    result = subprocess.run(
        [_pwsh(), "-NoProfile", "-NonInteractive", "-Command", script],
        env={
            **os.environ,
            "VERIFY_TEST_SCRIPT": str(
                REPO_ROOT / "Scripts/Invoke-KoreNetVerificationSuite.ps1"
            ),
            "VERIFY_TEST_FIXTURE": str(fixture),
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=True,
    )
    evidence = json.loads(result.stdout)
    assert evidence["status"] == expected
    assert evidence["withoutAddress"] == (["test/portal"] if expected == "FAIL" else [])


@pytest.mark.parametrize("correlation", ["906e5ab4-0881-4d39-bda9-67ab677dc793", None])
def test_supplied_correlation_reaches_receipt_and_results(tmp_path, correlation):
    arguments = [
        _pwsh(),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(REPO_ROOT / "Scripts/Invoke-KoreNetVerificationSuite.ps1"),
        "-SkipCluster",
        "-Only",
        "correlation-id-tracker",
        "-ReceiptDir",
        str(tmp_path),
    ]
    if correlation is not None:
        arguments.extend(["-CorrelationId", correlation])
    subprocess.run(
        arguments,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=True,
    )
    receipts = list(tmp_path.glob("RCPT-*.json"))
    assert len(receipts) == 1
    receipt = json.loads(receipts[0].read_text(encoding="utf-8-sig"))
    if correlation is not None:
        assert receipt["correlationId"] == correlation
    else:
        assert uuid.UUID(receipt["correlationId"]).version == 4
    assert receipt["results"]
    assert all(
        item["correlationId"] == receipt["correlationId"] for item in receipt["results"]
    )
    assert receipt["results"][0]["evidence"]["minted"] is (correlation is None)


def test_invalid_correlation_is_rejected_without_a_receipt(tmp_path):
    result = subprocess.run(
        [
            _pwsh(),
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(REPO_ROOT / "Scripts/Invoke-KoreNetVerificationSuite.ps1"),
            "-SkipCluster",
            "-Only",
            "correlation-id-tracker",
            "-ReceiptDir",
            str(tmp_path),
            "-CorrelationId",
            "invalid",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode != 0
    assert not list(tmp_path.glob("RCPT-*.json"))


def test_mcp_forwards_correlation_to_suite():
    source = (REPO_ROOT / "Tools/mcp-verification-server/src/index.ts").read_text(
        encoding="utf-8"
    )
    assert "'-CorrelationId', correlationId" in source
    assert "runSuite(correlationId, [...keys], query, skipCluster)" in source
    assert "runSuite(corrId, a.only, a.query, a.skipCluster)" in source


def test_catalog_records_wrap_the_entire_conditional_as_an_array():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    assert (
        "$records = @(if ($r.body -and $r.body.records) "
        "{ $r.body.records } else { @() })"
    ) in source
    assert (
        "$records = if ($r.body -and $r.body.records) "
        "{ @($r.body.records) } else { @() }"
    ) not in source


def test_banking_validator_prioritizes_the_canonical_korebank_host():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    banking_line = next(
        line for line in source.splitlines() if "Key='banking-site-validator'" in line
    )
    assert "Hosts=@('korebank','bank','elite','portal','banking')" in banking_line


def test_skip_cluster_probes_use_public_dns_instead_of_forcing_ingress_ip():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    assert (
        source.count(
            "$resolveArgs = @(if (-not $SkipCluster) "
            "{ '--resolve'; \"${Fqdn}:443:$IngressIP\" })"
        )
        == 2
    )
    assert "-o NUL @resolveArgs -w" in source
    assert "$TimeoutSec @resolveArgs -w" in source


def test_skip_cluster_capability_fallback_returns_an_fqdn():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    assert "$primary = $Candidates[0]" in source
    assert (
        "return $(if ($primary -like '*.*') { $primary } else { \"$primary.$Domain\" })"
        in source
    )
    assert "return $Candidates[0]" not in source


def test_catalog_accepts_complete_supersets_without_hiding_missing_domains():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    assert "$records.Count -ge $script:ExpectedSearchDomains.Count" in source
    assert "$records.Count -eq $script:ExpectedSearchDomains.Count" not in source
    assert "Where-Object { $_.status -ne 'PASS' }" in source


def test_idle_completed_treasury_migration_is_healthy():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    assert "$want -eq 0 -or $ready -ge $want" in source
    assert "scaled to 0 (idle/complete)" in source


def test_search_visibility_probes_the_service_liveness_contract_first():
    source = (REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1").read_text(
        encoding="utf-8"
    )

    search_line = next(
        line for line in source.splitlines() if "Key='search-bar-visibility'" in line
    )
    assert "Paths=@('/healthz','/health','/','/search')" in search_line

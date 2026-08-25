from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_catalog_records_wrap_the_entire_conditional_as_an_array():
    source = (
        REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1"
    ).read_text(encoding="utf-8")

    assert (
        "$records = @(if ($r.body -and $r.body.records) "
        "{ $r.body.records } else { @() })"
    ) in source
    assert (
        "$records = if ($r.body -and $r.body.records) "
        "{ @($r.body.records) } else { @() }"
    ) not in source


def test_banking_validator_prioritizes_the_canonical_korebank_host():
    source = (
        REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1"
    ).read_text(encoding="utf-8")

    banking_line = next(
        line for line in source.splitlines() if "Key='banking-site-validator'" in line
    )
    assert "Hosts=@('korebank','bank','elite','portal','banking')" in banking_line


def test_skip_cluster_probes_use_public_dns_instead_of_forcing_ingress_ip():
    source = (
        REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1"
    ).read_text(encoding="utf-8")

    assert source.count(
        "$resolveArgs = @(if (-not $SkipCluster) "
        "{ '--resolve'; \"${Fqdn}:443:$IngressIP\" })"
    ) == 2
    assert "-o NUL @resolveArgs -w" in source
    assert "$TimeoutSec @resolveArgs -w" in source


def test_skip_cluster_capability_fallback_returns_an_fqdn():
    source = (
        REPO_ROOT / "Scripts" / "Invoke-KoreNetVerificationSuite.ps1"
    ).read_text(encoding="utf-8")

    assert "$primary = $Candidates[0]" in source
    assert 'return $(if ($primary -like \'*.*\') { $primary } else { "$primary.$Domain" })' in source
    assert "return $Candidates[0]" not in source
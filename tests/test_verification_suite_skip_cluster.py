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
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "BondController.cs"


def _source() -> str:
    return CONTROLLER.read_text(encoding="utf-8-sig")


def test_bond_isin_reads_delegate_to_clearstream_resolver() -> None:
    source = _source()

    assert (
        'ProductionEndpointHelper.ResolveAsync(this, "get_clearstream_isin", '
        "new { isin })"
    ) in source
    assert (
        'ProductionEndpointHelper.ResolveAsync(this, "search_clearstream_isins", '
        "new { issuer, instrumentType })"
    ) in source


def test_bond_isin_reads_do_not_fabricate_registry_results() -> None:
    source = _source()
    start = source.index('[HttpGet("isin/{isin}")]')
    end = source.index('/// <summary>', source.index("SearchISIN", start))
    methods = source[start:end]

    for fabricated_result in (
        "found = true",
        'instrumentType = "NCD"',
        'status = "ACTIVE"',
        "DateTime.UtcNow.AddDays(-30)",
        "results = Array.Empty<object>()",
        "totalCount = 0",
    ):
        assert fabricated_result not in methods


def test_bond_isin_read_routes_require_authentication() -> None:
    source = _source()

    for route in ('[HttpGet("isin/{isin}")]', '[HttpGet("isin/search")]'):
        route_index = source.index(route)
        method_index = source.index("public ", route_index)
        assert "[Authorize]" in source[route_index:method_index]
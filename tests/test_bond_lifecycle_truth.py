from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "BondController.cs"


def _source() -> str:
    return CONTROLLER.read_text(encoding="utf-8")


def test_bond_mutations_delegate_to_production_resolver() -> None:
    source = _source()

    for operation in (
        '"bond/mature"',
        '"bond/redeem"',
        '"bond/coupon"',
        '"register_clearstream_isin"',
        '"ncd/issue"',
    ):
        assert f"ProductionEndpointHelper.ResolveAsync(this, {operation}" in source


def test_bond_mutations_do_not_fabricate_execution_evidence() -> None:
    source = _source()

    for fabricated_evidence in (
        'maturityId = $"MAT-',
        'redemptionId = $"RDM-',
        'couponId = $"CPN-',
        'registry = "KoreNet Global ISIN Registry"',
        'clearstreamRegistered = true',
        'status = "ISSUED"',
    ):
        assert fabricated_evidence not in source


def test_bond_mutation_routes_require_authentication() -> None:
    source = _source()

    for route in (
        '[HttpPost("{bondId}/mature")]',
        '[HttpPost("{bondId}/redeem")]',
        '[HttpPost("{bondId}/coupon")]',
        '[HttpPost("register-isin")]',
        '[HttpPost("ncd/issue")]',
    ):
        route_index = source.index(route)
        method_index = source.index("public ", route_index)
        assert "[Authorize]" in source[route_index:method_index]
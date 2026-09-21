from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "FabricGatewayAccountsController.cs"


def test_fabric_account_routes_require_authentication() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")
    header = source[: source.index("class FabricGatewayAccountsController")]
    assert "[Authorize]" in header
    assert "[AllowAnonymous]" not in header


def test_missing_financial_providers_fail_closed_without_zero_balances() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    for marker in (
        "balance_provider_unavailable",
        "positions_provider_unavailable",
        "summary_provider_unavailable",
        "sync_provider_unavailable",
    ):
        assert marker in source

    for marker in (
        "totalBalance = 0m",
        "totalNetPosition = 0m",
        "totalAssets = 0m",
        "totalLiabilities = 0m",
        "synced = true",
        "overrideSoftPass = true",
        'entities.Add("SOVEREIGN_GLOBAL")',
    ):
        assert marker not in source
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = (
    ROOT
    / "CardManagementPortal.Module"
    / "Controllers"
    / "EcosystemControlController.cs"
)
PROGRAM = ROOT / "CardManagementPortal.Module" / "Program.cs"


def test_kcm2_trading_relay_is_authenticated_and_read_only() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")
    program = PROGRAM.read_text(encoding="utf-8")

    assert "[Authorize]" in controller
    assert '[HttpGet("trading/panels")]' in controller
    assert '[HttpGet("trading/panels/{panelKey}")]' in controller
    assert "HttpMethod.Get" in controller
    assert "UNKNOWN_TRADING_PANEL" in controller
    assert 'CreateClient("TierOneTradingAPI")' in controller
    assert "trading/proposals" not in controller
    assert "trading/workspace" not in controller
    assert 'AddHttpClient("TierOneTradingAPI"' in program
    assert "http://tier-one-trading.default.svc.cluster.local/" in program
    assert "AuthorizationHeaderHandler" in program


def test_kcm2_relay_validates_panel_keys_by_shape_not_a_stale_allowlist() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")

    # contracts.PANELS also loads 74 dynamic upstream keys, so a hardcoded list
    # here would reject valid panels the moment the manifest grows.
    assert "panelKey.Length > 100" in controller
    assert "char.IsAsciiLetterOrDigit" in controller
    assert "UNKNOWN_TRADING_PANEL" in controller


def test_trading_host_is_not_presented_as_koretradex() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")

    surface = next(
        line
        for line in controller.splitlines()
        if "https://trading.korenet.cloud" in line and "new(" in line
    )

    # trading.korenet.cloud serves tier-one-trading; KoreTradeX is a separate platform.
    assert "Tier One Trading" in surface
    assert "koretradex" not in surface.lower()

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


def test_kcm2_relay_validates_upstream_panel_identifiers() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")

    methods = re.findall(
        r"public Task<IActionResult> GetTradingPanel\(.*?^    \}",
        controller,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert len(methods) == 1
    method = " ".join(methods[0].split())
    guard = (
        "if (string.IsNullOrWhiteSpace(panelKey) || panelKey.Length > 100 "
        "|| panelKey.Any(character => !char.IsAsciiLetterOrDigit(character) "
        "&& character != '-'))"
    )
    rejection = "return Task.FromResult<IActionResult>(NotFound(new"
    relay = 'return RelayTradingRead($"api/panels/{panelKey}", cancellationToken);'
    assert guard in method
    assert 'error = "UNKNOWN_TRADING_PANEL"' in method
    assert method.index(guard) < method.index(rejection) < method.index(relay)

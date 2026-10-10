import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "GodmodeOrchestratorController.cs"


def test_unimplemented_godmode_routes_fail_closed_without_business_claims() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    # kip.resync and ull.broadcast.settlement graduated from stub to real
    # implementations (KipResyncOrchestrator / ULL broadcast service), so the
    # unimplemented count is 14 while the total route count stays 19.
    assert source.count("return await ProviderUnavailableAsync(") == 14
    assert "Status503ServiceUnavailable" in source
    assert 'error = "provider_unavailable"' in source

    for marker in (
        "SOVEREIGNTY_ASSERTED",
        "SLIPS_GENERATED",
        "MONITORING_ACTIVE",
        "TRACE_COMPLETE",
        "BENEFICIARY_LEDGER",
        'status = "SYNCED"',
        'status = "BROADCAST"',
        'status = "EXECUTED"',
    ):
        assert marker not in source


def test_every_godmode_post_route_retains_lick_authentication() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")
    post_routes = re.findall(
        r"(?s)\[HttpPost\([^\]]+\)\].*?(?=\[Http(?:Get|Post)\(|\Z)", source
    )

    assert len(post_routes) == 19
    assert all("ValidateLickAuthAsync()" in route for route in post_routes)

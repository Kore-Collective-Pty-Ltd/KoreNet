import re
from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "SettlementMxUllOmniFinalController.cs"
)


def test_pacs008_generation_inherits_controller_authorization() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    route = source.index('[HttpPost("api/v1/mx/pacs008/generate")]')
    method = source.index("public async Task<IActionResult> GeneratePacs008", route)

    assert "[Authorize]" in source[: source.index("public class")]
    assert "[AllowAnonymous]" not in source[route:method]


def test_only_health_get_routes_allow_anonymous_access() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    anonymous_routes = re.findall(
        r'\[Http(?P<verb>Get|Post)\("(?P<route>[^"]+)"\)\]\s*\[AllowAnonymous\]',
        source,
    )

    assert anonymous_routes == [
        ("Get", "api/v1/settlement/health"),
        ("Get", "api/v1/mx/health"),
        ("Get", "api/v1/omnifinal/health"),
    ]
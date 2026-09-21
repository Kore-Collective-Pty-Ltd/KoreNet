import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLERS = ROOT / "KoreNet.API" / "Controllers"


def _source(name: str) -> str:
    return (CONTROLLERS / name).read_text(encoding="utf-8")


def _header(source: str) -> str:
    return source[: source.index("class ")]


def test_sovereign_write_controllers_require_authentication() -> None:
    for name in (
        "SovereignStackV1Controller.cs",
        "SovereignSignoffOverrideController.cs",
        "MilitarySovereignController.cs",
    ):
        header = _header(_source(name))
        assert "[Authorize]" in header, name
        assert "[AllowAnonymous]" not in header, name


def test_military_post_routes_never_override_authorization() -> None:
    source = _source("MilitarySovereignController.cs")
    assert not re.search(
        r"\[HttpPost\([^\]]+\)\]\s*\[AllowAnonymous\]", source
    )


def test_godmode_alternate_auth_covers_every_post_route() -> None:
    source = _source("GodmodeOrchestratorController.cs")
    post_routes = re.findall(
        r"(?s)\[HttpPost\([^\]]+\)\].*?(?=\[Http(?:Get|Post)\(|\Z)", source
    )

    assert len(post_routes) == 19
    assert all("ValidateLickAuthAsync()" in route for route in post_routes)
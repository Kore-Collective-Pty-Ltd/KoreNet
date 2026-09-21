import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APEX = ROOT / "KoreNet.API" / "Controllers" / "ApexSovereignController.cs"
CELESTIAL = ROOT / "KoreNet.API" / "Controllers" / "CelestialController.cs"


def _method(source: str, name: str) -> str:
    start = source.index(name)
    next_attribute = source.find("[Http", start)
    return source[start : next_attribute if next_attribute != -1 else len(source)]


def test_mutating_routes_do_not_override_authorization() -> None:
    for controller in (APEX, CELESTIAL):
        source = controller.read_text(encoding="utf-8")
        assert "[Authorize]" in source[: source.index("class ")]
        assert not re.search(
            r'\[HttpPost\([^\]]+\)\]\s*\[AllowAnonymous\]', source
        ), controller


def test_apex_status_routes_never_execute_orchestration() -> None:
    source = APEX.read_text(encoding="utf-8")

    genesis_status = _method(source, "GetGenesisPhase10Status")
    assert "ExecuteGenesisPhase10Async" not in genesis_status
    assert "StatusCode(501" in genesis_status

    system_status = _method(source, "GetSystemStatus")
    assert "Orchestrate" not in system_status
    assert "StatusCode(501" in system_status


def test_celestial_status_uses_read_only_alignment_api() -> None:
    source = CELESTIAL.read_text(encoding="utf-8")
    status = _method(source, "GetCelestialStatus")

    assert "GetAlignmentStatusAsync" in status
    assert "ExecuteCelestial" not in status
    assert "ActivateOmegaCelestial" not in status
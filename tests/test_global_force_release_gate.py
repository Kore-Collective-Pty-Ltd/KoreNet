from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = (
    ROOT / "KoreNet.API" / "Controllers" / "GlobalForceReleaseController.cs"
)


def test_force_release_execution_requires_authenticated_principal() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")
    header = source[: source.index("class GlobalForceReleaseController")]

    assert "[Authorize]" in header
    assert "[AllowAnonymous]" not in header
    assert source.count("BypassFlagsForbidden") == 2
    assert 'User.FindFirst("sub")' in source


def test_force_release_context_never_enables_bypass_controls() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    for field in (
        "BypassPreservation",
        "BypassGate",
        "BypassHumanAck",
        "BypassLickValidation",
        "BypassIdempotency",
    ):
        assert source.count(f"{field} = false") == 2

    assert "Request.Headers[ForceHeaderName]" not in source
    assert "ForceHeaderName" not in source
    assert "BypassGate = request" not in source
    assert "BypassHumanAck = request" not in source
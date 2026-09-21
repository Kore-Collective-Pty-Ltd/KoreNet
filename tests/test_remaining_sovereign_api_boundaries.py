import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLERS = ROOT / "KoreNet.API" / "Controllers"
EMERGENCY_PAYROLL = CONTROLLERS / "EmergencyPayrollSovereignController.cs"
QUANTUM_HANDSHAKE = CONTROLLERS / "QuantumHandshakeSovereignController.cs"


def _controller_header(source: str) -> str:
    return source[: source.index("class ")]


def test_emergency_payroll_requires_authenticated_principal() -> None:
    source = EMERGENCY_PAYROLL.read_text(encoding="utf-8")
    header = _controller_header(source)

    assert "[Authorize]" in header
    assert "[AllowAnonymous]" not in header


def test_quantum_handshake_requires_jwt_and_real_lick_validation() -> None:
    source = QUANTUM_HANDSHAKE.read_text(encoding="utf-8")
    header = _controller_header(source)

    assert "[Authorize]" in header
    assert "[AllowAnonymous]" not in header
    assert 'TryGetValue("LickAuthenticated"' in source
    assert "lick_auth_required" in source


def test_quantum_controller_never_fabricates_execution_or_credentials() -> None:
    source = QUANTUM_HANDSHAKE.read_text(encoding="utf-8")

    forbidden = (
        "RandomNumberGenerator",
        "sessionToken",
        "handshakeComplete = true",
        'status = "ESTABLISHED"',
        'status = "GFO_COMPLETE"',
        "godmodeVerified = true",
        "superadminOverrideVerified = true",
    )
    for marker in forbidden:
        assert marker not in source

    assert len(re.findall(r"Status501NotImplemented", source)) == 2
    assert 'status = "NOT_READY"' in source
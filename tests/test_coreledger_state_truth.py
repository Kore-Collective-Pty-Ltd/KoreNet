from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _method(route: str) -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index(route)
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_uv_visibility_does_not_assert_spendability() -> None:
    method = _method('[HttpPost("uv/visibility")]')

    assert "visible = true" not in method
    assert 'apoState = "SPENDABLE"' not in method
    assert "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE" not in method


def test_uv_visibility_reports_only_dashboard_evidence() -> None:
    method = _method('[HttpPost("uv/visibility")]')

    assert 'source = "visibility_dashboard"' in method
    assert "dashboard.SystemHealth.OverallHealth" in method
    assert "apoStateAsserted = false" in method
    assert "apoStateUnavailableReason" in method


def test_ncd_tracking_fails_closed_without_a_source() -> None:
    method = _method('[HttpGet("ncd-tracking")]')

    assert "StatusCode(503" in method
    assert 'error = "ncd_source_unavailable"' in method
    assert 'source = "none"' not in method
    assert "activeNCDs = 0" not in method
    assert "totalFaceValue = 0m" not in method

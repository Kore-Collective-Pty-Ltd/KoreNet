from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _tracking_method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpGet("bonds-tracking")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_bond_tracking_requires_authentication_and_persisted_source() -> None:
    method = _tracking_method()

    assert "[Authorize]" in method
    assert "_dbContext.BondRecords" in method
    assert ".AsNoTracking()" in method
    assert 'source = "bond_records"' in method


def test_bond_tracking_aggregates_without_cross_currency_sum() -> None:
    method = _tracking_method()

    assert "activeBonds = active.Count" in method
    assert "maturedBonds = maturedCount" in method
    assert ".GroupBy(bond => bond.Currency" in method
    assert "activeFaceValueByCurrency" in method
    assert "totalFaceValue =" not in method


def test_bond_tracking_reports_missing_coupon_schedule_truthfully() -> None:
    method = _tracking_method()

    assert "couponExposureAvailable = false" in method
    assert "couponExposureUnavailableReason" in method
    assert "totalCouponsOutstanding = 0m" not in method
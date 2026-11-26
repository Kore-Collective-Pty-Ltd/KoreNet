from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "CoreLedgerController.cs"


def _progression_method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpGet("progression")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_progression_uses_persisted_status_projection() -> None:
    method = _progression_method()

    assert "[Authorize]" in method
    assert "_dbContext.PaymentStatusViews" in method
    assert ".AsNoTracking()" in method
    assert 'source = "payment_status_view"' in method
    assert "totalPayments = statuses.Count" in method


def test_progression_maps_only_persisted_evidence() -> None:
    method = _progression_method()

    assert "payment.CustomerVisible" in method
    assert "payment.FundsAvailable" in method
    assert 'payment.CurrentState, "SPENDABLE"' in method
    assert "payment.IsFrozen" in method
    assert 'payment.VisibilityState, "HELD_POST_CREDIT"' in method
    assert "terminalFailureStates.Contains(payment.CurrentState)" in method


def test_progression_does_not_invent_dependable_state() -> None:
    method = _progression_method()

    assert "dependable = (int?)null" in method
    assert "dependableEvidenceAvailable = false" in method
    assert "dependableEvidenceUnavailableReason" in method
    assert "dependable = 0" not in method
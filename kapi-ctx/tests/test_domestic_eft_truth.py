from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "TransferController.cs"
)


def _method() -> str:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("domestic-eft")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_domestic_eft_is_authenticated_and_fails_closed() -> None:
    method = _method()

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method
    assert "StatusCodes.Status503ServiceUnavailable" in method
    assert "domestic_eft_provider_unavailable" in method


def test_domestic_eft_does_not_fabricate_execution_evidence() -> None:
    method = _method()

    assert "success = true" not in method
    assert 'settlementStatus = "EXECUTED"' not in method
    assert "DomesticEftTransferInitiated" not in method
    assert "EnqueueRegenerationAsync" not in method
    assert "sarbReference" not in method
    assert 'amlScreening = "PASSED"' not in method
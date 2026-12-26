from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "KoreNet.API" / "Handlers" / "TransferHandler.cs"
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "TransferController.cs"


def test_fiat_conversion_has_no_synthetic_rate_or_balance_mutation() -> None:
    source = HANDLER.read_text(encoding="utf-8-sig")
    start = source.index("public async Task<TransferResult> ProcessFiatConversionAsync")
    end = source.index(
        "public async Task<TransferResult> ProcessLickExtractionAsync", start
    )
    method = source[start:end]

    assert "Fiat conversion provider is unavailable." in method
    assert "convertedAmount = amount * 1.0" not in method
    assert "UpdateBalanceAsync" not in method
    assert 'Status = "Completed"' not in method
    assert "Success = true" not in method


def test_fiat_conversion_route_requires_auth_and_reflects_failure() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("fiat-conversion")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert "[Authorize" in method
    assert "result.Success" in method
    assert "StatusCodes.Status503ServiceUnavailable" in method

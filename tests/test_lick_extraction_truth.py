from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "LICK.Module" / "Services" / "LiquidityService.cs"
HANDLER = ROOT / "KoreNet.API" / "Handlers" / "TransferHandler.cs"
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "TransferController.cs"


def test_liquidity_service_does_not_treat_audit_as_extraction() -> None:
    source = SERVICE.read_text(encoding="utf-8-sig")
    start = source.index("public async Task<string> ExtractLiquidityAsync")
    end = source.index("private async Task ValidateKrptSchemaAsync", start)
    method = source[start:end]

    assert 'return "LIQUIDITY_EXTRACTED"' not in method
    assert "LiquidityExtractionRejected" in method
    assert "audit logging is not execution acknowledgement" in method


def test_handler_stops_before_wallet_payout_without_extraction_ack() -> None:
    source = HANDLER.read_text(encoding="utf-8-sig")
    start = source.index(
        "public async Task<TransferResult> ProcessLickExtractionAsync(LickExtractionCommand command)"
    )
    end = source.index("private static bool ShouldExecuteUsdtWalletPayout", start)
    method = source[start:end]

    extraction = method.index("ExtractLiquidityAsync")
    payout = method.index("TryExecuteUsdtErc20PayoutAsync")
    assert "catch (InvalidOperationException ex)" in method[extraction:payout]
    assert (
        "Liquidity extraction returned no acknowledgement." in method[extraction:payout]
    )


def test_lick_extraction_route_is_authenticated_and_reflects_failure() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("lick-extraction")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert "[Authorize" in method
    assert "result.Success" in method
    assert "StatusCodes.Status503ServiceUnavailable" in method

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "KoreNet.API" / "Services" / "OvexBitcoinService.cs"
OVEX = ROOT / "KoreNet.API" / "Controllers" / "OvexController.cs"
TRANSFER = ROOT / "KoreNet.API" / "Controllers" / "TransferController.cs"


def test_ovex_service_has_no_synthetic_provider_fallbacks() -> None:
    source = SERVICE.read_text(encoding="utf-8-sig")

    assert "return 1500000m" not in source
    assert 'return $"OVEX_ORDER_' not in source
    assert 'txHash = $"OVEX_HOLD_' not in source
    assert "OVEX order was not acknowledged" in source
    assert "OVEX account balance was not acknowledged" in source
    assert "CultureInfo.InvariantCulture" in source
    assert "price > 0" in source
    assert source.index(
        "External withdrawal requires confirmed order-fill evidence"
    ) < source.index("PlaceOvexBuyOrderAsync(amountBtc")


def test_purchase_units_and_acknowledgements_are_explicit() -> None:
    service = SERVICE.read_text(encoding="utf-8-sig")
    ovex = OVEX.read_text(encoding="utf-8-sig")
    transfer = TRANSFER.read_text(encoding="utf-8-sig")
    start = transfer.index('[HttpPost("ovex-bitcoin")]')
    end = transfer.index("/// <summary>", start + 1)
    alias = transfer[start:end]

    assert "PurchaseBitcoinForZarAsync" in service
    assert "PurchaseBitcoinForZarAsync(request.AmountZar" in ovex
    assert "string.IsNullOrWhiteSpace(result.OrderId)" in ovex
    assert "[Authorize" in alias
    assert "[AllowAnonymous]" not in alias
    assert "result.Success && !string.IsNullOrWhiteSpace(result.OrderId)" in alias

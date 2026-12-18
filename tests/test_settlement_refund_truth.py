from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLERS = ROOT / "KoreNet.API" / "Controllers"
SERVICE = ROOT / "KoreNet.API" / "Services" / "IRealTimeSettlementService.cs"


def test_settlement_initiation_uses_gateway_acknowledgement() -> None:
    controller = (CONTROLLERS / "KoreSettlementController.cs").read_text(encoding="utf-8")
    service = SERVICE.read_text(encoding="utf-8")

    assert "await _settlementService.ProcessSettlementAsync" in controller
    assert 'settlementId = $"KSET-' not in controller
    assert "INVALID_GATEWAY_ACK" in service
    assert "gatewayResult.Reference" in service
    assert 'gatewayResult?.Status ?? "SETTLED"' not in service


def test_unsupported_multi_party_and_refund_routes_fail_closed() -> None:
    settlement = (CONTROLLERS / "KoreSettlementController.cs").read_text(encoding="utf-8")
    payment = (CONTROLLERS / "PaymentExecutionController.cs").read_text(encoding="utf-8")

    assert "multi_party_settlement_provider_unavailable" in settlement
    assert 'settlementId = $"KSET-MP-' not in settlement
    assert "refund_provider_unavailable" in payment
    assert 'refundId = $"RF-' not in payment
    assert 'status = "REFUND_ACCEPTED"' not in payment
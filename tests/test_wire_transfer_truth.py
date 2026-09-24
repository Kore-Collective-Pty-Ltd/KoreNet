from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "TransferController.cs"
)


def _wire_method(source: str) -> str:
    start = source.index('[HttpPost("wire")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_generic_wire_route_is_authenticated_and_fails_closed() -> None:
    method = _wire_method(CONTROLLER.read_text(encoding="utf-8-sig"))

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method
    assert "StatusCodes.Status503ServiceUnavailable" in method
    assert "wire_transfer_provider_unavailable" in method


def test_generic_wire_route_does_not_fabricate_execution_evidence() -> None:
    method = _wire_method(CONTROLLER.read_text(encoding="utf-8-sig"))

    assert "success = true" not in method
    assert 'settlementStatus = "EXECUTED"' not in method
    assert "forcedOpsResults" not in method
    assert "kycCleared" not in method
    assert "SHA256.HashData" not in method
    assert "EnqueueRegenerationAsync" not in method
    assert "WireTransferInitiated" not in method
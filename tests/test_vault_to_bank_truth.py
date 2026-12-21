from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "TransferController.cs"
)


def test_vault_to_bank_requires_auth_and_provider_acknowledgement() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("vault-to-bank")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method
    assert "result.Success &&" in method
    assert "result.TransferId" in method
    assert "result.TransactionId" in method
    assert "StatusCodes.Status502BadGateway" in method
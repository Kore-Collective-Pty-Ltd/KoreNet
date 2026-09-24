from pathlib import Path


CONTROLLER = (
    Path(__file__).resolve().parents[1]
    / "KoreNet.API"
    / "Controllers"
    / "TransferController.cs"
)


def _route(source: str, route: str) -> str:
    start = source.index(f'[HttpPost("{route}")]')
    end = source.index("/// <summary>", start + 1)
    return source[start:end]


def test_vault_to_vault_requires_auth_and_provider_acknowledgement() -> None:
    method = _route(CONTROLLER.read_text(encoding="utf-8-sig"), "vault-to-vault")

    assert "[Authorize]" in method
    assert "[AllowAnonymous]" not in method
    assert "result.Success" in method
    assert "result.TransferId" in method
    assert "StatusCodes.Status502BadGateway" in method


def test_vault_to_account_fails_before_fabricating_execution() -> None:
    method = _route(CONTROLLER.read_text(encoding="utf-8-sig"), "vault-to-account")

    assert "[Authorize]" in method
    assert "StatusCodes.Status503ServiceUnavailable" in method
    assert "vault_to_account_provider_unavailable" in method
    assert "Success = true" not in method
    assert "VaultToAccountTransferInitiated" not in method
    assert "EnqueueRegenerationAsync" not in method
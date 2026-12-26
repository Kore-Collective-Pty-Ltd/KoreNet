from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "KoreNet.API" / "Handlers" / "TransferHandler.cs"
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "TransferController.cs"


def test_vault_debit_requires_blockchain_acknowledgement() -> None:
    source = HANDLER.read_text(encoding="utf-8-sig")
    start = source.index(
        "public async Task<TransferResult> ProcessCryptoTransferAsync(HandlerCryptoTransferRequest request)"
    )
    end = source.index(
        "public async Task<TransferResult> ProcessCryptoTransferAsync(string fromVaultId",
        start,
    )
    method = source[start:end]

    gate = method.index("var acknowledged = blockchainResult.Success")
    debit = method.index("UpdateBalanceAsync(request.FromVaultId, -request.Amount)")
    assert gate < debit
    assert "Blockchain transfer was not acknowledged." in method
    assert "return blockchainResult;" in method[gate:debit]


def test_crypto_transfer_route_requires_auth_and_evidence() -> None:
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index('[HttpPost("crypto-transfer")]')
    end = source.index("/// <summary>", start + 1)
    method = source[start:end]

    assert "[Authorize" in method
    assert "[AllowAnonymous]" not in method
    assert "result.Success &&" in method
    assert "result.BlockchainTxId" in method
    assert "result.TransactionHash" in method

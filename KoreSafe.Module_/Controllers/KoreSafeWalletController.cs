using KoreSafe.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreSafe.Module.Controllers;

[ApiController]
[Route("api/wallets")]
public class KoreSafeWalletController : ControllerBase
{
    private readonly IKoreSafeService _service;

    public KoreSafeWalletController(IKoreSafeService service)
    {
        _service = service;
    }

    [HttpGet]
    public async Task<IActionResult> ListWallets()
    {
        var wallets = await _service.GetAllWalletsAsync();
        return Ok(new { success = true, count = wallets.Count, wallets });
    }

    [HttpGet("{walletId}")]
    public async Task<IActionResult> GetWallet(string walletId)
    {
        var wallet = await _service.GetWalletAsync(walletId);
        if (wallet is null)
            return NotFound(new { success = false, error = "Wallet not found" });

        return Ok(new { success = true, wallet });
    }

    [HttpPost]
    public async Task<IActionResult> CreateWallet([FromBody] CreateWalletBody body)
    {
        var result = await _service.CreateWalletAsync(new WalletCreationRequest(
            body.Name ?? "KoreSafe Wallet",
            body.SecurityLevel ?? "sovereign",
            body.SupportedChains ?? new List<string> { "ETH", "BTC", "TRON", "BSC" },
            body.EnableFiat,
            body.EnableSovereign,
            body.EnableDigital));

        return Ok(result);
    }

    [HttpPost("{walletId}/transactions")]
    public async Task<IActionResult> ExecuteTransaction(string walletId, [FromBody] ExecuteTransactionBody body)
    {
        var result = await _service.ExecuteTransactionAsync(new TransactionRequest(
            walletId,
            body.Chain ?? "ETH",
            body.ToAddress ?? string.Empty,
            body.Amount,
            body.Currency ?? "USD"));

        if (!result.Success)
            return BadRequest(result);

        return Ok(result);
    }

    public sealed class CreateWalletBody
    {
        public string? Name { get; set; }
        public string? SecurityLevel { get; set; }
        public List<string>? SupportedChains { get; set; }
        public bool EnableFiat { get; set; }
        public bool EnableSovereign { get; set; } = true;
        public bool EnableDigital { get; set; } = true;
    }

    public sealed class ExecuteTransactionBody
    {
        public string? Chain { get; set; }
        public string? ToAddress { get; set; }
        public double Amount { get; set; }
        public string? Currency { get; set; }
    }
}

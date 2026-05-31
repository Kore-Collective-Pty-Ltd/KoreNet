using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Banking.Module.Services;

namespace Banking.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class BankingController : ControllerBase
{
    private readonly IBankingService _bankingService;
    private readonly ILogger<BankingController> _logger;

    public BankingController(IBankingService bankingService, ILogger<BankingController> logger) { _bankingService = bankingService; _logger = logger; }

    [HttpPost("accounts")]
    public async Task<IActionResult> CreateAccount([FromBody] CreateAccountRequest request, CancellationToken ct) => Ok(await _bankingService.CreateAccountAsync(request, ct));

    [HttpPut("accounts/{accountId}")]
    public async Task<IActionResult> UpdateAccount(string accountId, [FromBody] UpdateAccountRequest request, CancellationToken ct) => Ok(await _bankingService.UpdateAccountAsync(accountId, request, ct));

    [HttpPost("accounts/{accountId}/freeze")]
    public async Task<IActionResult> FreezeAccount(string accountId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _bankingService.FreezeAccountAsync(accountId, reason, lickSignature, ct));

    [HttpPost("accounts/{accountId}/unfreeze")]
    public async Task<IActionResult> UnfreezeAccount(string accountId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _bankingService.UnfreezeAccountAsync(accountId, lickSignature, ct));

    [HttpGet("accounts/{accountId}")]
    public async Task<IActionResult> GetAccount(string accountId, CancellationToken ct) { var acct = await _bankingService.GetAccountAsync(accountId, ct); return acct == null ? NotFound() : Ok(acct); }

    [HttpGet("accounts")]
    public async Task<IActionResult> QueryAccounts([FromQuery] string? bankId, [FromQuery] string? accountType, [FromQuery] string? currency, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _bankingService.QueryAccountsAsync(new AccountQuery(bankId, accountType, currency, status, limit), ct));

    [HttpPost("transfers")]
    public async Task<IActionResult> InitiateTransfer([FromBody] TransferRequest request, CancellationToken ct) => Ok(await _bankingService.InitiateTransferAsync(request, ct));

    [HttpGet("transfers/{transferId}")]
    public async Task<IActionResult> GetTransferStatus(string transferId, CancellationToken ct) => Ok(await _bankingService.GetTransferStatusAsync(transferId, ct));

    [HttpGet("accounts/{accountId}/statement")]
    public async Task<IActionResult> GetStatement(string accountId, [FromQuery] DateTime? fromDate, [FromQuery] DateTime? toDate, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _bankingService.GetStatementAsync(accountId, new StatementQuery(fromDate, toDate, limit), ct));

    [HttpPost("accounts/{accountId}/reconcile")]
    public async Task<IActionResult> ReconcileAccount(string accountId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _bankingService.ReconcileAccountAsync(accountId, lickSignature, ct));

    [HttpGet("accounts/{accountId}/balance")]
    public async Task<IActionResult> GetBalance(string accountId, CancellationToken ct) => Ok(await _bankingService.GetBalanceAsync(accountId, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _bankingService.GetHealthAsync(), module = "Banking", version = "7.7.7" });
}

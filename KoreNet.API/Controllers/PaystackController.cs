using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Paystack Integration Controller — Version 7.7.7
/// Full production Paystack integration: transaction init/verify, transfers,
/// transfer recipient management, bank account resolution, balance, bank list.
/// Route: /api/v1/payments/paystack
/// </summary>
[ApiController]
[Route("api/v1/payments/paystack")]
[Authorize]
public class PaystackController : ControllerBase
{

    private readonly ILogger<PaystackController> _logger;
private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IAuditTrail _auditTrail;
    private readonly IPaystackService _paystack;
    private readonly IKoreIdService _koreIdService;

    public PaystackController(
        ILogger<PaystackController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService, IAuditTrail auditTrail,
        IPaystackService paystack, IKoreIdService koreIdService)
    {
        _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _auditTrail = auditTrail;
        _paystack = paystack;
        _koreIdService = koreIdService;
    }
    /// <summary>
    /// Initialize a Paystack transaction. Returns authorization_url to redirect the customer.
    /// Amount is in the lowest denomination of the currency (kobo for NGN, pesewas for GHS).
    /// </summary>
    [HttpPost("transaction/initialize")]
    public async Task<IActionResult> InitializeTransaction([FromBody] PaystackInitRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Paystack: initializing transaction {Reference} — {Amount} {Currency} for {Email}", request.Reference, request.Amount, request.Currency, request.Email);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _paystack.InitializeTransactionAsync(request.Email, request.Amount, request.Currency, request.Reference, request.CallbackUrl, ct);
            return Ok(new { success = true, koreId, authorizationUrl = result.AuthorizationUrl, accessCode = result.AccessCode, reference = result.Reference, provider = "paystack", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack InitializeTransaction failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Verify a Paystack transaction by reference.</summary>
    [HttpGet("transaction/verify/{reference}")]
    public async Task<IActionResult> VerifyTransaction(string reference, CancellationToken ct)
    {
        try
        {
            var result = await _paystack.VerifyTransactionAsync(reference, ct);
            return Ok(new { success = true, reference = result.Reference, status = result.Status, gatewayResponse = result.GatewayResponse, amount = result.Amount, currency = result.Currency, paidAt = result.PaidAt, channel = result.Channel, provider = "paystack", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack VerifyTransaction failed for {Reference}", reference); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Create a transfer recipient (bank account to send money to).</summary>
    [HttpPost("transfer/recipient")]
    public async Task<IActionResult> CreateTransferRecipient([FromBody] PaystackRecipientRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _paystack.CreateTransferRecipientAsync(request.Type, request.Name, request.AccountNumber, request.BankCode, request.Currency, ct);
            return Ok(new { success = true, recipientCode = result.RecipientCode, type = result.Type, name = result.Name, accountNumber = result.AccountNumber, bankCode = result.BankCode, active = result.Active, provider = "paystack", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack CreateTransferRecipient failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Initiate a transfer to a recipient. Amount in lowest denomination (kobo for NGN).</summary>
    [HttpPost("transfer/initiate")]
    public async Task<IActionResult> InitiateTransfer([FromBody] PaystackTransferRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Paystack: initiating transfer {Amount} to {RecipientCode}", request.Amount, request.RecipientCode);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _paystack.InitiateTransferAsync(request.Source, request.Amount, request.RecipientCode, request.Reason, ct);
            return Ok(new { success = true, koreId, transferCode = result.TransferCode, reference = result.Reference, status = result.Status, amount = result.Amount, provider = "paystack", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack InitiateTransfer failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Verify a Paystack transfer by reference.</summary>
    [HttpGet("transfer/verify/{reference}")]
    public async Task<IActionResult> VerifyTransfer(string reference, CancellationToken ct)
    {
        try
        {
            var result = await _paystack.VerifyTransferAsync(reference, ct);
            return Ok(new { success = true, transferCode = result.TransferCode, reference = result.Reference, status = result.Status, amount = result.Amount, provider = "paystack", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack VerifyTransfer failed for {Reference}", reference); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Resolve a bank account number to get the registered account name.</summary>
    [HttpGet("bank/resolve")]
    public async Task<IActionResult> ResolveAccount([FromQuery] string accountNumber, [FromQuery] string bankCode, CancellationToken ct)
    {
        try
        {
            var result = await _paystack.ResolveAccountNumberAsync(accountNumber, bankCode, ct);
            return Ok(new { success = true, accountNumber = result.AccountNumber, accountName = result.AccountName, bankCode = result.BankCode, provider = "paystack", timestamp = result.ResolvedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack ResolveAccount failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get Paystack account balances (per currency, amounts in kobo).</summary>
    [HttpGet("balance")]
    public async Task<IActionResult> GetBalances(CancellationToken ct)
    {
        try
        {
            var balances = await _paystack.GetBalancesAsync(ct);
            return Ok(new { success = true, balances, provider = "paystack", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack GetBalances failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>List supported banks for a country (default: Nigeria).</summary>
    [HttpGet("banks")]
    [AllowAnonymous]
    public async Task<IActionResult> ListBanks([FromQuery] string country = "nigeria", CancellationToken ct = default)
    {
        try
        {
            var banks = await _paystack.ListBanksAsync(country, ct);
            return Ok(new { success = true, country, banks, count = banks.Length, provider = "paystack", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Paystack ListBanks failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>
    /// Endpoint: health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")] [AllowAnonymous] public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    [HttpGet("readiness")] [AllowAnonymous] public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    [HttpGet("metrics")] [AllowAnonymous] public IActionResult Metrics() => Ok(new { service = "Paystack", version = "7.7.7", uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow });
    [HttpPost("lick/authenticate")]
    public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "lick/authenticate", request, ct);
    [HttpPost("uv/visibility")]
    public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "uv/visibility", request, ct);
    [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
    [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
    [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

public class PaystackInitRequest
{
    public string Email { get; set; } = string.Empty;
    public long Amount { get; set; }
    public string Currency { get; set; } = "NGN";
    public string Reference { get; set; } = string.Empty;
    public string CallbackUrl { get; set; } = string.Empty;
}

public class PaystackRecipientRequest
{
    public string Type { get; set; } = "nuban";
    public string Name { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string BankCode { get; set; } = string.Empty;
    public string Currency { get; set; } = "NGN";
}

public class PaystackTransferRequest
{
    public string Source { get; set; } = "balance";
    public long Amount { get; set; }
    public string RecipientCode { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}

using Microsoft.AspNetCore.Mvc;
using UMA.Module.Services;
using UMA.Module.Models;
using System.Security.Cryptography;

namespace UMA.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public class UMAController : ControllerBase
{
    private readonly IUMAService _umaService;
    private readonly ILogger<UMAController> _logger;

    public UMAController(IUMAService umaService, ILogger<UMAController> logger)
    {
        _umaService = umaService;
        _logger = logger;
    }

    /// <summary>
    /// Resolve a UMA address to get receiver information
    /// </summary>
    [HttpGet("resolve/{umaAddress}")]
    public async Task<IActionResult> ResolveAddress(string umaAddress, CancellationToken ct)
    {
        var nonce = Request.Headers["X-UMA-Nonce"].FirstOrDefault() ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
        var signature = Request.Headers["X-UMA-Signature"].FirstOrDefault() ?? "";
        var timestamp = long.TryParse(Request.Headers["X-UMA-Timestamp"].FirstOrDefault(), out var ts) 
            ? ts 
            : DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var senderDomain = Request.Headers["X-UMA-Sender-Domain"].FirstOrDefault() ?? "korenet.cloud";

        var result = await _umaService.ResolveUMAAddressAsync(
            new ResolveAddressRequest(umaAddress, senderDomain, nonce, signature, timestamp),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Validate a UMA address format
    /// </summary>
    [HttpGet("validate/{umaAddress}")]
    public async Task<IActionResult> ValidateAddress(string umaAddress, CancellationToken ct)
    {
        var result = await _umaService.ValidateUMAAddressAsync(umaAddress, ct);
        return Ok(result);
    }

    /// <summary>
    /// Lookup a UMA address
    /// </summary>
    [HttpGet("lookup/{umaAddress}")]
    public async Task<IActionResult> LookupAddress(string umaAddress, [FromQuery] bool includeVaspInfo = false, CancellationToken ct = default)
    {
        var result = await _umaService.LookupUMAAddressAsync(umaAddress, includeVaspInfo, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Create a payment request (payreq callback)
    /// </summary>
    [HttpPost("payreq")]
    public async Task<IActionResult> CreatePaymentRequest([FromBody] CreatePaymentRequestDto request, CancellationToken ct)
    {
        TravelRuleData? travelRuleInfo = null;
        if (request.TravelRuleInfo != null)
        {
            travelRuleInfo = new TravelRuleData
            {
                OriginatorName = request.TravelRuleInfo.OriginatorName,
                OriginatorAccountNumber = request.TravelRuleInfo.OriginatorAccountNumber,
                OriginatorAddress = request.TravelRuleInfo.OriginatorAddress,
                OriginatorCountry = request.TravelRuleInfo.OriginatorCountry,
                BeneficiaryName = request.TravelRuleInfo.BeneficiaryName,
                BeneficiaryAccountNumber = request.TravelRuleInfo.BeneficiaryAccountNumber,
                BeneficiaryAddress = request.TravelRuleInfo.BeneficiaryAddress,
                BeneficiaryCountry = request.TravelRuleInfo.BeneficiaryCountry
            };
        }

        var result = await _umaService.CreatePaymentRequestAsync(
            new CreatePaymentRequestInput(
                request.ReceiverUma,
                request.SenderUma,
                request.Amount,
                request.Currency,
                request.ReceivingCurrency,
                request.PayerIdentifier,
                request.PayerName,
                request.PayerEmail,
                travelRuleInfo,
                request.Comment,
                request.Metadata
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(new
        {
            pr = result.Bolt11Invoice,
            routes = Array.Empty<object>(),
            paymentHash = result.PaymentHash,
            amount = result.AmountSats,
            currency = result.ReceivingCurrency,
            exchangeRate = result.ExchangeRate,
            expiresAt = result.ExpiresAt
        });
    }

    /// <summary>
    /// LNURL-pay callback endpoint for specific user
    /// </summary>
    [HttpGet("payreq/{username}")]
    public async Task<IActionResult> PayReqCallback(
        string username,
        [FromQuery] long amount,
        [FromQuery] string? currency,
        [FromQuery] string? payerData,
        CancellationToken ct)
    {
        var domain = Request.Host.Host;
        var receiverUma = $"${username}@{domain}";

        var result = await _umaService.CreatePaymentRequestAsync(
            new CreatePaymentRequestInput(
                receiverUma,
                "",
                amount,
                currency ?? "SAT",
                currency ?? "SAT",
                null,
                null,
                null,
                null,
                null,
                null
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { status = "ERROR", reason = result.ErrorMessage });

        return Ok(new
        {
            pr = result.Bolt11Invoice,
            routes = Array.Empty<object>(),
            successAction = new
            {
                tag = "message",
                message = $"Payment to {receiverUma} successful"
            }
        });
    }

    /// <summary>
    /// Get payment request details
    /// </summary>
    [HttpGet("payreq/status/{paymentRequestId}")]
    public async Task<IActionResult> GetPaymentRequest(string paymentRequestId, CancellationToken ct)
    {
        var result = await _umaService.GetPaymentRequestAsync(paymentRequestId, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Execute a payment
    /// </summary>
    [HttpPost("pay")]
    public async Task<IActionResult> ExecutePayment([FromBody] ExecutePaymentDto request, CancellationToken ct)
    {
        var result = await _umaService.ExecutePaymentAsync(
            new ExecutePaymentInput(
                request.PaymentRequestId,
                request.Bolt11Invoice,
                request.MaxFeeSats,
                request.TimeoutSeconds
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get payment status
    /// </summary>
    [HttpGet("pay/status/{paymentId}")]
    public async Task<IActionResult> GetPaymentStatus(string paymentId, [FromQuery] string? paymentHash, CancellationToken ct)
    {
        var result = await _umaService.GetPaymentStatusAsync(paymentId, paymentHash, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get supported currencies
    /// </summary>
    [HttpGet("currencies")]
    public async Task<IActionResult> GetCurrencies([FromQuery] string? vaspDomain, CancellationToken ct)
    {
        var result = await _umaService.GetSupportedCurrenciesAsync(vaspDomain, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get exchange rate
    /// </summary>
    [HttpGet("rate")]
    public async Task<IActionResult> GetExchangeRate(
        [FromQuery] string from,
        [FromQuery] string to,
        [FromQuery] long amount,
        CancellationToken ct)
    {
        var result = await _umaService.GetExchangeRateAsync(from, to, amount, ct);

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Register a VASP
    /// </summary>
    [HttpPost("vasp/register")]
    public async Task<IActionResult> RegisterVASP([FromBody] RegisterVASPDto request, CancellationToken ct)
    {
        var result = await _umaService.RegisterVASPAsync(
            new RegisterVASPInput(
                request.Domain,
                request.Name,
                request.PublicKey,
                request.SigningKey,
                request.EncryptionKey,
                request.Lei,
                request.SupportedCurrencies,
                request.ComplianceProvider,
                request.CallbackUrl
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get VASP information
    /// </summary>
    [HttpGet("vasp/{domain}")]
    public async Task<IActionResult> GetVASPInfo(string domain, CancellationToken ct)
    {
        var result = await _umaService.GetVASPInfoAsync(domain, null, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Submit Travel Rule data
    /// </summary>
    [HttpPost("compliance/travelrule")]
    public async Task<IActionResult> SubmitTravelRule([FromBody] SubmitTravelRuleDto request, CancellationToken ct)
    {
        var travelRuleInfo = new TravelRuleData
        {
            OriginatorName = request.TravelRuleInfo.OriginatorName,
            OriginatorAccountNumber = request.TravelRuleInfo.OriginatorAccountNumber,
            OriginatorAddress = request.TravelRuleInfo.OriginatorAddress,
            OriginatorCountry = request.TravelRuleInfo.OriginatorCountry,
            BeneficiaryName = request.TravelRuleInfo.BeneficiaryName,
            BeneficiaryAccountNumber = request.TravelRuleInfo.BeneficiaryAccountNumber,
            BeneficiaryAddress = request.TravelRuleInfo.BeneficiaryAddress,
            BeneficiaryCountry = request.TravelRuleInfo.BeneficiaryCountry
        };

        var result = await _umaService.SubmitTravelRuleDataAsync(
            new SubmitTravelRuleInput(
                request.PaymentId,
                travelRuleInfo,
                request.ComplianceProvider
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get compliance report
    /// </summary>
    [HttpGet("compliance/report/{transactionId}")]
    public async Task<IActionResult> GetComplianceReport(string transactionId, CancellationToken ct)
    {
        var result = await _umaService.GetComplianceReportAsync(transactionId, null, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// UMA callback endpoint for receiving payments
    /// </summary>
    [HttpPost("callback")]
    public async Task<IActionResult> UMACallback([FromBody] UMACallbackDto callback, CancellationToken ct)
    {
        _logger.LogInformation("Received UMA callback: {PaymentHash}", callback.PaymentHash);
        
        return Ok(new { status = "received", paymentHash = callback.PaymentHash });
    }
}

// DTOs for API requests
public record CreatePaymentRequestDto(
    string ReceiverUma,
    string SenderUma,
    long Amount,
    string Currency,
    string ReceivingCurrency,
    string? PayerIdentifier,
    string? PayerName,
    string? PayerEmail,
    TravelRuleInfoDto? TravelRuleInfo,
    string? Comment,
    Dictionary<string, string>? Metadata
);

public record TravelRuleInfoDto(
    string OriginatorName,
    string? OriginatorAccountNumber,
    string? OriginatorAddress,
    string? OriginatorCountry,
    string BeneficiaryName,
    string? BeneficiaryAccountNumber,
    string? BeneficiaryAddress,
    string? BeneficiaryCountry
);

public record ExecutePaymentDto(
    string PaymentRequestId,
    string Bolt11Invoice,
    long MaxFeeSats,
    int TimeoutSeconds
);

public record RegisterVASPDto(
    string Domain,
    string Name,
    string PublicKey,
    string SigningKey,
    string EncryptionKey,
    string? Lei,
    List<string> SupportedCurrencies,
    string? ComplianceProvider,
    string CallbackUrl
);

public record SubmitTravelRuleDto(
    string PaymentId,
    TravelRuleInfoDto TravelRuleInfo,
    string? ComplianceProvider
);

public record UMACallbackDto(
    string PaymentHash,
    string? Preimage,
    long? AmountSats,
    string? Status
);

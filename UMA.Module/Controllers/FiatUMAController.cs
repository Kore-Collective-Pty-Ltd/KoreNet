using Microsoft.AspNetCore.Mvc;
using UMA.Module.Services;
using UMA.Module.Models;

namespace UMA.Module.Controllers;

/// <summary>
/// Fiat UMA Controller - extends UMA protocol for traditional bank transfers
/// Provides endpoints for fiat currency payments through UMA address resolution
/// Routes actual fund movement through Kore Orchestrator and Router
/// </summary>
[ApiController]
[Route("api/uma/fiat")]
public class FiatUMAController : ControllerBase
{
    private readonly IFiatUMAService _fiatUmaService;
    private readonly ILogger<FiatUMAController> _logger;

    public FiatUMAController(IFiatUMAService fiatUmaService, ILogger<FiatUMAController> logger)
    {
        _fiatUmaService = fiatUmaService;
        _logger = logger;
    }

    /// <summary>
    /// Health check for fiat UMA service
    /// </summary>
    [HttpGet("health")]
    public async Task<IActionResult> GetHealth()
    {
        var result = await _fiatUmaService.GetHealthAsync();
        return Ok(result);
    }

    /// <summary>
    /// Resolve a fiat UMA address to bank account details
    /// </summary>
    [HttpGet("resolve/{umaAddress}")]
    public async Task<IActionResult> ResolveFiatAddress(string umaAddress, CancellationToken ct)
    {
        _logger.LogInformation("Resolving fiat UMA address: {Address}", umaAddress);
        
        var result = await _fiatUmaService.ResolveFiatAddressAsync(umaAddress, ct);

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Validate a fiat UMA address format
    /// </summary>
    [HttpGet("validate/{umaAddress}")]
    public async Task<IActionResult> ValidateFiatAddress(string umaAddress, CancellationToken ct)
    {
        var result = await _fiatUmaService.ValidateFiatAddressAsync(umaAddress, ct);
        return Ok(result);
    }

    /// <summary>
    /// Register a fiat payout profile for a UMA address
    /// </summary>
    [HttpPost("profile")]
    public async Task<IActionResult> RegisterFiatProfile([FromBody] RegisterFiatProfileDto request, CancellationToken ct)
    {
        _logger.LogInformation("Registering fiat profile for: {Address}", request.UmaAddress);

        var bankAccount = new BankAccountDetails
        {
            AccountNumber = request.AccountNumber,
            AccountHolder = request.AccountHolder,
            BankName = request.BankName,
            BranchCode = request.BranchCode,
            SwiftBic = request.SwiftBic,
            Iban = request.Iban,
            RoutingNumber = request.RoutingNumber,
            AccountType = request.AccountType ?? "PERSONAL_ACCOUNT",
            Country = request.Country ?? "ZA"
        };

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

        var result = await _fiatUmaService.RegisterFiatProfileAsync(
            new RegisterFiatProfileInput(
                request.UmaAddress,
                bankAccount,
                request.SupportedCurrencies ?? new List<string> { "ZAR" },
                travelRuleInfo
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get fiat payout profile by UMA address
    /// </summary>
    [HttpGet("profile/{umaAddress}")]
    public async Task<IActionResult> GetFiatProfile(string umaAddress, CancellationToken ct)
    {
        var result = await _fiatUmaService.GetFiatProfileAsync(umaAddress, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Create a fiat payment request
    /// </summary>
    [HttpPost("payreq")]
    public async Task<IActionResult> CreateFiatPaymentRequest([FromBody] CreateFiatPaymentRequestDto request, CancellationToken ct)
    {
        _logger.LogInformation("Creating fiat payment request: {Amount} {Currency} to {Receiver}",
            request.Amount, request.Currency, request.ReceiverUma);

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

        var result = await _fiatUmaService.CreateFiatPaymentRequestAsync(
            new CreateFiatPaymentRequestInput(
                request.SenderUma,
                request.ReceiverUma,
                request.Amount,
                request.Currency,
                request.SourceVaultId,
                request.Reference,
                travelRuleInfo,
                request.Metadata
            ),
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Execute a fiat payment through Kore Orchestrator
    /// </summary>
    [HttpPost("pay")]
    public async Task<IActionResult> ExecuteFiatPayment([FromBody] ExecuteFiatPaymentDto request, CancellationToken ct)
    {
        _logger.LogInformation("Executing fiat payment: {Amount} {Currency} from {Sender} to {Receiver}",
            request.Amount, request.Currency, request.SenderUma, request.ReceiverUma);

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

        var result = await _fiatUmaService.ExecuteFiatPaymentAsync(
            new ExecuteFiatPaymentInput
            {
                PaymentRequestId = request.PaymentRequestId ?? $"FIAT-REQ-{DateTime.UtcNow:yyyyMMddHHmmss}",
                SenderUma = request.SenderUma,
                ReceiverUma = request.ReceiverUma,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceVaultId = request.SourceVaultId,
                Reference = request.Reference,
                FlashSettle = request.FlashSettle,
                TravelRuleInfo = travelRuleInfo
            },
            ct
        );

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get fiat payment status
    /// </summary>
    [HttpGet("pay/status/{paymentId}")]
    public async Task<IActionResult> GetFiatPaymentStatus(string paymentId, CancellationToken ct)
    {
        var result = await _fiatUmaService.GetFiatPaymentStatusAsync(paymentId, ct);

        if (!result.Success)
            return NotFound(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>
    /// Get supported fiat currencies
    /// </summary>
    [HttpGet("currencies")]
    public async Task<IActionResult> GetSupportedCurrencies(CancellationToken ct)
    {
        var result = await _fiatUmaService.GetSupportedFiatCurrenciesAsync(ct);
        return Ok(result);
    }

    /// <summary>
    /// Get supported banks for fiat transfers
    /// </summary>
    [HttpGet("banks")]
    public async Task<IActionResult> GetSupportedBanks([FromQuery] string? country, CancellationToken ct)
    {
        var result = await _fiatUmaService.GetSupportedBanksAsync(country, ct);
        return Ok(result);
    }

    /// <summary>
    /// Quick transfer endpoint - resolve address and execute payment in one call
    /// </summary>
    [HttpPost("quick-transfer")]
    public async Task<IActionResult> QuickTransfer([FromBody] QuickFiatTransferDto request, CancellationToken ct)
    {
        _logger.LogInformation("Quick fiat transfer: {Amount} {Currency} to {Receiver}",
            request.Amount, request.Currency, request.ReceiverUma);

        // First resolve the receiver's bank account
        var resolveResult = await _fiatUmaService.ResolveFiatAddressAsync(request.ReceiverUma, ct);
        if (!resolveResult.Success)
        {
            return BadRequest(new { error = $"Could not resolve receiver: {resolveResult.ErrorMessage}" });
        }

        // Then execute the payment
        var payResult = await _fiatUmaService.ExecuteFiatPaymentAsync(
            new ExecuteFiatPaymentInput
            {
                PaymentRequestId = $"QUICK-{DateTime.UtcNow:yyyyMMddHHmmss}",
                SenderUma = request.SenderUma ?? "$system@korenet.cloud/fiat",
                ReceiverUma = request.ReceiverUma,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceVaultId = request.SourceVaultId,
                Reference = request.Reference,
                FlashSettle = request.FlashSettle,
                TravelRuleInfo = null
            },
            ct
        );

        if (!payResult.Success)
            return BadRequest(new { error = payResult.ErrorMessage });

        return Ok(new
        {
            success = true,
            paymentId = payResult.PaymentId,
            koreId = payResult.KoreId,
            uetr = payResult.Uetr,
            transferId = payResult.TransferId,
            amount = payResult.Amount,
            currency = payResult.Currency,
            status = payResult.Status,
            beneficiary = new
            {
                umaAddress = request.ReceiverUma,
                bankAccount = resolveResult.BankAccount
            }
        });
    }
}

// DTOs for Fiat UMA API requests

public record RegisterFiatProfileDto(
    string UmaAddress,
    string AccountNumber,
    string AccountHolder,
    string BankName,
    string BranchCode,
    string SwiftBic,
    string? Iban,
    string? RoutingNumber,
    string? AccountType,
    string? Country,
    List<string>? SupportedCurrencies,
    FiatTravelRuleInfoDto? TravelRuleInfo
);

public record CreateFiatPaymentRequestDto(
    string SenderUma,
    string ReceiverUma,
    decimal Amount,
    string Currency,
    string? SourceVaultId,
    string? Reference,
    FiatTravelRuleInfoDto? TravelRuleInfo,
    Dictionary<string, string>? Metadata
);

public record ExecuteFiatPaymentDto(
    string? PaymentRequestId,
    string SenderUma,
    string ReceiverUma,
    decimal Amount,
    string Currency,
    string? SourceVaultId,
    string? Reference,
    bool FlashSettle,
    FiatTravelRuleInfoDto? TravelRuleInfo
);

public record QuickFiatTransferDto(
    string? SenderUma,
    string ReceiverUma,
    decimal Amount,
    string Currency,
    string? SourceVaultId,
    string? Reference,
    bool FlashSettle = true
);

public record FiatTravelRuleInfoDto(
    string OriginatorName,
    string? OriginatorAccountNumber,
    string? OriginatorAddress,
    string? OriginatorCountry,
    string BeneficiaryName,
    string? BeneficiaryAccountNumber,
    string? BeneficiaryAddress,
    string? BeneficiaryCountry
);

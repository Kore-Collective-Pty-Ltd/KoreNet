using UMA.Module.Models;

namespace UMA.Module.Services;

/// <summary>
/// Interface for Fiat UMA Service - extends UMA protocol for traditional bank transfers
/// This service handles fiat currency payments through the UMA address resolution system
/// while routing actual fund movement through the Kore Orchestrator and Router
/// </summary>
public interface IFiatUMAService
{
    /// <summary>
    /// Resolve a fiat UMA address to bank account details
    /// </summary>
    Task<ResolveFiatAddressResult> ResolveFiatAddressAsync(string umaAddress, CancellationToken ct = default);
    
    /// <summary>
    /// Validate a fiat UMA address format
    /// </summary>
    Task<ValidateFiatAddressResult> ValidateFiatAddressAsync(string umaAddress, CancellationToken ct = default);
    
    /// <summary>
    /// Register a fiat payout profile for a UMA address
    /// </summary>
    Task<RegisterFiatProfileResult> RegisterFiatProfileAsync(RegisterFiatProfileInput input, CancellationToken ct = default);
    
    /// <summary>
    /// Get fiat payout profile by UMA address
    /// </summary>
    Task<GetFiatProfileResult> GetFiatProfileAsync(string umaAddress, CancellationToken ct = default);
    
    /// <summary>
    /// Create a fiat payment request
    /// </summary>
    Task<CreateFiatPaymentRequestResult> CreateFiatPaymentRequestAsync(CreateFiatPaymentRequestInput input, CancellationToken ct = default);
    
    /// <summary>
    /// Execute a fiat payment through Kore Orchestrator
    /// </summary>
    Task<ExecuteFiatPaymentResult> ExecuteFiatPaymentAsync(ExecuteFiatPaymentInput input, CancellationToken ct = default);
    
    /// <summary>
    /// Get fiat payment status
    /// </summary>
    Task<GetFiatPaymentStatusResult> GetFiatPaymentStatusAsync(string paymentId, CancellationToken ct = default);
    
    /// <summary>
    /// Get supported fiat currencies
    /// </summary>
    Task<GetFiatCurrenciesResult> GetSupportedFiatCurrenciesAsync(CancellationToken ct = default);
    
    /// <summary>
    /// Get supported banks for fiat transfers
    /// </summary>
    Task<GetSupportedBanksResult> GetSupportedBanksAsync(string? country, CancellationToken ct = default);
    
    /// <summary>
    /// Health check for fiat UMA service
    /// </summary>
    Task<FiatHealthCheckResult> GetHealthAsync();
}

// Result records for fiat UMA operations

public record ResolveFiatAddressResult(
    bool Success,
    string? UmaAddress,
    BankAccountDetails? BankAccount,
    List<string>? SupportedCurrencies,
    bool IsVerified,
    string? ErrorMessage
);

public record ValidateFiatAddressResult(
    bool IsValid,
    string? Username,
    string? Domain,
    bool IsFiatAddress,
    string? ErrorMessage
);

public record RegisterFiatProfileInput(
    string UmaAddress,
    BankAccountDetails BankAccount,
    List<string> SupportedCurrencies,
    TravelRuleData? TravelRuleInfo
);

public record RegisterFiatProfileResult(
    bool Success,
    string? ProfileId,
    string? UmaAddress,
    DateTime? CreatedAt,
    string? ErrorMessage
);

public record GetFiatProfileResult(
    bool Success,
    FiatPayoutProfile? Profile,
    string? ErrorMessage
);

public record CreateFiatPaymentRequestInput(
    string SenderUma,
    string ReceiverUma,
    decimal Amount,
    string Currency,
    string? SourceVaultId,
    string? Reference,
    TravelRuleData? TravelRuleInfo,
    Dictionary<string, string>? Metadata
);

public record CreateFiatPaymentRequestResult(
    bool Success,
    string? PaymentRequestId,
    string? ReceiverUma,
    decimal Amount,
    string? Currency,
    BankAccountDetails? BeneficiaryAccount,
    DateTime? ExpiresAt,
    string? ErrorMessage
);

public record ExecuteFiatPaymentResult(
    bool Success,
    string? PaymentId,
    string? KoreId,
    string? Uetr,
    string? TransferId,
    decimal Amount,
    string? Currency,
    string? Status,
    DateTime? SettledAt,
    string? ErrorMessage
);

public record GetFiatPaymentStatusResult(
    bool Success,
    string? PaymentId,
    string? KoreId,
    string? Uetr,
    string? Status,
    decimal Amount,
    string? Currency,
    DateTime? CreatedAt,
    DateTime? SettledAt,
    BankAccountDetails? BeneficiaryAccount,
    string? FailureReason,
    string? ErrorMessage
);

public record GetFiatCurrenciesResult(
    bool Success,
    List<FiatCurrencyInfo>? Currencies,
    string? ErrorMessage
);

public record FiatCurrencyInfo(
    string Code,
    string Name,
    string Symbol,
    int Decimals,
    decimal MinAmount,
    decimal MaxAmount
);

public record GetSupportedBanksResult(
    bool Success,
    List<FiatBankInfo>? Banks,
    string? ErrorMessage
);

public record FiatHealthCheckResult(
    bool IsHealthy,
    string Version,
    DateTime Timestamp,
    string FiatProtocolVersion,
    bool OrchestratorConnected,
    bool RouterConnected
);

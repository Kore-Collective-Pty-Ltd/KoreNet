using Common.Fabric.Services;

namespace SettlementClearing.Module.Services;

/// <summary>
/// KMA/UMA Integration Interface for SettlementClearing Module — Version 7.7.7
/// Provides cross-integration with Kore Money Access (KMA) and Universal Money Address (UMA)
/// </summary>
public interface ISettlementClearingKmaUmaIntegration
{
    // KMA Address Resolution
    Task<KmaAddressResolutionResult> ResolveKmaAddressAsync(string kmaAddress, CancellationToken ct = default);
    Task<bool> ValidateKmaAddressAsync(string kmaAddress, CancellationToken ct = default);
    Task<KmaMoneyVisibilityResult> GetKmaMoneyVisibilityAsync(string kmaAddress, CancellationToken ct = default);

    // UMA Address Resolution
    Task<UmaAddressResolutionResult> ResolveUmaAddressAsync(string umaAddress, CancellationToken ct = default);
    Task<bool> ValidateUmaAddressAsync(string umaAddress, CancellationToken ct = default);

    // KMA/UMA Payment Routing
    Task<KmaUmaPaymentResult> RoutePaymentViaKmaAsync(KmaUmaPaymentRequest request, CancellationToken ct = default);
    Task<KmaUmaPaymentResult> RoutePaymentViaUmaAsync(KmaUmaPaymentRequest request, CancellationToken ct = default);
    Task<KmaUmaPaymentStatus> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default);

    // Cross-Module Integration
    Task<KmaUmaComplianceResult> VerifyKmaUmaComplianceAsync(string address, decimal amount, string currency, CancellationToken ct = default);
    Task<KmaUmaHealthResult> GetKmaUmaHealthAsync(CancellationToken ct = default);
}

// KMA Resolution Records
public record KmaAddressResolutionResult(bool Success, string KmaAddress, string? KoreId, string? ReceiverName, List<string> SupportedCurrencies, decimal? TotalBalanceUsd, string? Error);
public record KmaMoneyVisibilityResult(bool Success, string KmaAddress, decimal TotalBalanceUsd, List<KmaMoneySource> Sources, string? Error);
public record KmaMoneySource(string SourceType, string SourceId, string Currency, decimal Balance, decimal BalanceUsd);

// UMA Resolution Records
public record UmaAddressResolutionResult(bool Success, string UmaAddress, string? VaspDomain, string? KoreId, List<string> SupportedCurrencies, bool KycVerified, string? Error);

// Payment Records
public record KmaUmaPaymentRequest(string Uetr, string SenderAddress, string ReceiverAddress, decimal Amount, string Currency, string? Reference, string Protocol, string LickSignature);
public record KmaUmaComplianceRequest(string Address, decimal Amount, string Currency);
public record KmaUmaPaymentResult(bool Success, string PaymentId, string Protocol, string Status, string? TransactionHash, string? Uetr, DateTime ProcessedAt, string? Error);
public record KmaUmaPaymentStatus(bool Success, string PaymentId, string Protocol, string Status, DateTime? SettledAt, string? Error);

// Compliance & Health Records
public record KmaUmaComplianceResult(bool Success, string Address, bool IsCompliant, string ComplianceStatus, List<string> Checks, string? Error);
public record KmaUmaHealthResult(bool Success, bool KmaHealthy, bool UmaHealthy, string KmaEndpoint, string UmaEndpoint, DateTime CheckedAt);

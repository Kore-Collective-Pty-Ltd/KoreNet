using UMA.Module.Models;

namespace UMA.Module.Services;

public interface IUMAService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    
    // UMA Address Resolution
    Task<ResolveAddressResult> ResolveUMAAddressAsync(ResolveAddressRequest request, CancellationToken ct = default);
    Task<ValidateAddressResult> ValidateUMAAddressAsync(string umaAddress, CancellationToken ct = default);
    Task<LookupAddressResult> LookupUMAAddressAsync(string umaAddress, bool includeVaspInfo, CancellationToken ct = default);
    
    // Payment Request
    Task<CreatePaymentRequestResult> CreatePaymentRequestAsync(CreatePaymentRequestInput request, CancellationToken ct = default);
    Task<GetPaymentRequestResult> GetPaymentRequestAsync(string paymentRequestId, CancellationToken ct = default);
    
    // Payment Execution
    Task<ExecutePaymentResult> ExecutePaymentAsync(ExecutePaymentInput request, CancellationToken ct = default);
    Task<GetPaymentStatusResult> GetPaymentStatusAsync(string paymentId, string? paymentHash, CancellationToken ct = default);
    
    // Travel Rule Compliance
    Task<SubmitTravelRuleResult> SubmitTravelRuleDataAsync(SubmitTravelRuleInput request, CancellationToken ct = default);
    Task<GetTravelRuleStatusResult> GetTravelRuleStatusAsync(string paymentId, string? complianceId, CancellationToken ct = default);
    
    // VASP Management
    Task<RegisterVASPResult> RegisterVASPAsync(RegisterVASPInput request, CancellationToken ct = default);
    Task<GetVASPInfoResult> GetVASPInfoAsync(string? domain, string? vaspId, CancellationToken ct = default);
    Task<VerifySignatureResult> VerifyVASPSignatureAsync(VerifySignatureInput request, CancellationToken ct = default);
    
    // Currency and Exchange
    Task<GetCurrenciesResult> GetSupportedCurrenciesAsync(string? vaspDomain, CancellationToken ct = default);
    Task<GetExchangeRateResult> GetExchangeRateAsync(string fromCurrency, string toCurrency, long amount, CancellationToken ct = default);
    
    // Invoice Management
    Task<CreateInvoiceResult> CreateInvoiceAsync(CreateInvoiceInput request, CancellationToken ct = default);
    Task<DecodeInvoiceResult> DecodeInvoiceAsync(string bolt11Invoice, CancellationToken ct = default);
    
    // Compliance
    Task<RegisterTransactionResult> RegisterTransactionWithComplianceAsync(RegisterTransactionInput request, CancellationToken ct = default);
    Task<GetComplianceReportResult> GetComplianceReportAsync(string? transactionId, string? paymentId, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, string UmaProtocolVersion);

// Address Resolution records
public record ResolveAddressRequest(
    string UmaAddress,
    string SenderVaspDomain,
    string Nonce,
    string Signature,
    long Timestamp
);

public record ResolveAddressResult(
    bool Success,
    string? ReceiverUma,
    string? ReceiverVaspDomain,
    List<CurrencyInfo>? Currencies,
    long MinSendableSats,
    long MaxSendableSats,
    string? CallbackUrl,
    bool KycStatus,
    string? UmaVersion,
    string? ComplianceProvider,
    string? ErrorMessage
);

public record ValidateAddressResult(
    bool IsValid,
    string? Username,
    string? Domain,
    string? ErrorMessage
);

public record LookupAddressResult(
    bool Success,
    string? UmaAddress,
    string? VaspDomain,
    bool IsActive,
    VASPRegistration? VaspInfo,
    string? ErrorMessage
);

// Payment Request records
public record CreatePaymentRequestInput(
    string ReceiverUma,
    string SenderUma,
    long Amount,
    string Currency,
    string ReceivingCurrency,
    string? PayerIdentifier,
    string? PayerName,
    string? PayerEmail,
    TravelRuleData? TravelRuleInfo,
    string? Comment,
    Dictionary<string, string>? Metadata
);

public record CreatePaymentRequestResult(
    bool Success,
    string? PaymentRequestId,
    string? Bolt11Invoice,
    long AmountSats,
    string? ReceivingCurrency,
    double ExchangeRate,
    long ExpiresAt,
    string? PaymentHash,
    string? ErrorMessage
);

public record GetPaymentRequestResult(
    bool Success,
    string? PaymentRequestId,
    string? ReceiverUma,
    string? SenderUma,
    long Amount,
    string? Currency,
    string? Status,
    string? Bolt11Invoice,
    long CreatedAt,
    long ExpiresAt,
    string? ErrorMessage
);

// Payment Execution records
public record ExecutePaymentInput(
    string PaymentRequestId,
    string Bolt11Invoice,
    long MaxFeeSats,
    int TimeoutSeconds
);

public record ExecutePaymentResult(
    bool Success,
    string? PaymentId,
    string? PaymentHash,
    string? Preimage,
    long AmountPaidSats,
    long FeePaidSats,
    string? Status,
    long SettledAt,
    string? ErrorMessage
);

public record GetPaymentStatusResult(
    bool Success,
    string? PaymentId,
    string? PaymentHash,
    string? Status,
    long AmountSats,
    long FeeSats,
    long CreatedAt,
    long SettledAt,
    string? Preimage,
    string? FailureReason,
    string? ErrorMessage
);

// Travel Rule records
public record SubmitTravelRuleInput(
    string PaymentId,
    TravelRuleData TravelRuleInfo,
    string? ComplianceProvider
);

public record SubmitTravelRuleResult(
    bool Success,
    string? ComplianceId,
    string? Status,
    string? ErrorMessage
);

public record GetTravelRuleStatusResult(
    bool Success,
    string? ComplianceId,
    string? Status,
    bool IsCompliant,
    List<string>? ComplianceFlags,
    string? ErrorMessage
);

// VASP records
public record RegisterVASPInput(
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

public record RegisterVASPResult(
    bool Success,
    string? VaspId,
    string? Domain,
    string? RegisteredAt,
    string? ErrorMessage
);

public record GetVASPInfoResult(
    bool Success,
    VASPRegistration? VaspInfo,
    string? ErrorMessage
);

public record VerifySignatureInput(
    string Domain,
    string Message,
    string Signature,
    long Timestamp
);

public record VerifySignatureResult(
    bool Success,
    bool IsValid,
    string? VaspId,
    string? ErrorMessage
);

// Currency records
public record GetCurrenciesResult(
    bool Success,
    List<CurrencyInfo>? Currencies,
    string? ErrorMessage
);

public record GetExchangeRateResult(
    bool Success,
    string? FromCurrency,
    string? ToCurrency,
    double Rate,
    long ConvertedAmount,
    long Timestamp,
    long ExpiresAt,
    string? ErrorMessage
);

// Invoice records
public record CreateInvoiceInput(
    long AmountSats,
    string? Description,
    string? DescriptionHash,
    long ExpirySeconds,
    string? FallbackAddress,
    Dictionary<string, string>? Metadata
);

public record CreateInvoiceResult(
    bool Success,
    string? Bolt11Invoice,
    string? PaymentHash,
    long ExpiresAt,
    string? ErrorMessage
);

public record DecodeInvoiceResult(
    bool Success,
    string? PaymentHash,
    long AmountSats,
    string? Description,
    string? Destination,
    long Timestamp,
    long Expiry,
    string? ErrorMessage
);

// Compliance records
public record RegisterTransactionInput(
    string PaymentId,
    string PaymentHash,
    string SenderUma,
    string ReceiverUma,
    long AmountSats,
    string Currency,
    TravelRuleData? TravelRuleInfo,
    string? ComplianceProvider
);

public record RegisterTransactionResult(
    bool Success,
    string? TransactionId,
    string? ComplianceStatus,
    string? ErrorMessage
);

public record GetComplianceReportResult(
    bool Success,
    string? TransactionId,
    string? ComplianceStatus,
    bool IsCompliant,
    List<ComplianceCheckResult>? Checks,
    string? ReportUrl,
    string? ErrorMessage
);

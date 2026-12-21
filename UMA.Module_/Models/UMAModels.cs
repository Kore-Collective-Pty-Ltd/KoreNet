namespace UMA.Module.Models;

/// <summary>
/// UMA Address representation following the UMA protocol specification
/// Format: $username@domain (e.g., $alice@vasp.com)
/// </summary>
public record UMAAddress
{
    public required string Username { get; init; }
    public required string Domain { get; init; }
    public string FullAddress => $"${Username}@{Domain}";
    
    public static UMAAddress? Parse(string address)
    {
        if (string.IsNullOrWhiteSpace(address))
            return null;
            
        var cleanAddress = address.TrimStart('$');
        var parts = cleanAddress.Split('@');
        
        if (parts.Length != 2)
            return null;
            
        return new UMAAddress
        {
            Username = parts[0],
            Domain = parts[1]
        };
    }
    
    public static bool IsValid(string address)
    {
        return Parse(address) != null;
    }
}

/// <summary>
/// VASP (Virtual Asset Service Provider) information
/// </summary>
public record VASPRegistration
{
    public required string VaspId { get; init; }
    public required string Domain { get; init; }
    public required string Name { get; init; }
    public required string PublicKey { get; init; }
    public required string SigningKey { get; init; }
    public required string EncryptionKey { get; init; }
    public string? Lei { get; init; }
    public required List<string> SupportedCurrencies { get; init; }
    public string? ComplianceProvider { get; init; }
    public required string CallbackUrl { get; init; }
    public bool IsVerified { get; init; }
    public DateTime RegisteredAt { get; init; }
}

/// <summary>
/// Currency option for UMA payments
/// </summary>
public record CurrencyInfo
{
    public required string Code { get; init; }
    public required string Name { get; init; }
    public required string Symbol { get; init; }
    public required int Decimals { get; init; }
    public required double ExchangeRateToSats { get; init; }
    public required long MinSendable { get; init; }
    public required long MaxSendable { get; init; }
}

/// <summary>
/// UMA payment request
/// </summary>
public record UMAPaymentRequest
{
    public required string PaymentRequestId { get; init; }
    public required string ReceiverUma { get; init; }
    public required string SenderUma { get; init; }
    public required long Amount { get; init; }
    public required string Currency { get; init; }
    public required string ReceivingCurrency { get; init; }
    public string? Bolt11Invoice { get; init; }
    public string? PaymentHash { get; init; }
    public required string Status { get; init; }
    public required DateTime CreatedAt { get; init; }
    public required DateTime ExpiresAt { get; init; }
    public TravelRuleData? TravelRuleInfo { get; init; }
    public Dictionary<string, string>? Metadata { get; init; }
}

/// <summary>
/// Travel Rule compliance data
/// </summary>
public record TravelRuleData
{
    public required string OriginatorName { get; init; }
    public string? OriginatorAccountNumber { get; init; }
    public string? OriginatorAddress { get; init; }
    public string? OriginatorCountry { get; init; }
    public string? OriginatorDateOfBirth { get; init; }
    public string? OriginatorPlaceOfBirth { get; init; }
    public required string BeneficiaryName { get; init; }
    public string? BeneficiaryAccountNumber { get; init; }
    public string? BeneficiaryAddress { get; init; }
    public string? BeneficiaryCountry { get; init; }
    public string? OriginatingVaspName { get; init; }
    public string? OriginatingVaspLei { get; init; }
    public string? BeneficiaryVaspName { get; init; }
    public string? BeneficiaryVaspLei { get; init; }
}

/// <summary>
/// UMA payment execution result
/// </summary>
public record UMAPaymentResult
{
    public required string PaymentId { get; init; }
    public required string PaymentHash { get; init; }
    public string? Preimage { get; init; }
    public required long AmountPaidSats { get; init; }
    public required long FeePaidSats { get; init; }
    public required string Status { get; init; }
    public DateTime? SettledAt { get; init; }
    public string? FailureReason { get; init; }
}

/// <summary>
/// Exchange rate quote
/// </summary>
public record ExchangeRateQuote
{
    public required string FromCurrency { get; init; }
    public required string ToCurrency { get; init; }
    public required double Rate { get; init; }
    public required long ConvertedAmount { get; init; }
    public required DateTime Timestamp { get; init; }
    public required DateTime ExpiresAt { get; init; }
}

/// <summary>
/// Compliance check result
/// </summary>
public record ComplianceCheckResult
{
    public required string CheckType { get; init; }
    public required string Status { get; init; }
    public required string Result { get; init; }
    public required DateTime Timestamp { get; init; }
}

/// <summary>
/// UMA transaction record for compliance
/// </summary>
public record UMATransaction
{
    public required string TransactionId { get; init; }
    public required string PaymentId { get; init; }
    public required string PaymentHash { get; init; }
    public required string SenderUma { get; init; }
    public required string ReceiverUma { get; init; }
    public required long AmountSats { get; init; }
    public required string Currency { get; init; }
    public required string ComplianceStatus { get; init; }
    public bool IsCompliant { get; init; }
    public List<ComplianceCheckResult>? ComplianceChecks { get; init; }
    public TravelRuleData? TravelRuleInfo { get; init; }
    public required DateTime CreatedAt { get; init; }
}

/// <summary>
/// LNURL-pay callback response
/// </summary>
public record LnurlPayResponse
{
    public required string Callback { get; init; }
    public required long MinSendable { get; init; }
    public required long MaxSendable { get; init; }
    public required string Tag { get; init; }
    public string? Metadata { get; init; }
    public List<CurrencyInfo>? Currencies { get; init; }
    public bool? PayerData { get; init; }
    public string? CommentAllowed { get; init; }
}

/// <summary>
/// BOLT-11 invoice details
/// </summary>
public record Bolt11InvoiceDetails
{
    public required string PaymentHash { get; init; }
    public required long AmountSats { get; init; }
    public string? Description { get; init; }
    public required string Destination { get; init; }
    public required DateTime Timestamp { get; init; }
    public required long ExpirySeconds { get; init; }
}

/// <summary>
/// UMA protocol version information
/// </summary>
public static class UMAProtocol
{
    public const string Version = "1.0";
    public const string ProtocolPrefix = "uma";
    public const string AddressPrefix = "$";
    public const int DefaultExpirySeconds = 3600;
    public const int MaxCommentLength = 255;
}

/// <summary>
/// Payment status enumeration
/// </summary>
public enum PaymentStatus
{
    Pending,
    Processing,
    Completed,
    Failed,
    Expired,
    Cancelled
}

/// <summary>
/// Compliance status enumeration
/// </summary>
public enum ComplianceStatus
{
    Pending,
    InReview,
    Approved,
    Rejected,
    RequiresAdditionalInfo
}

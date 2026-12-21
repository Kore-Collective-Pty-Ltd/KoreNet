namespace UMA.Module.Models;

/// <summary>
/// Fiat UMA Address representation for bank transfers
/// Format: $username@domain/fiat (e.g., $alice@vasp.com/fiat)
/// The /fiat suffix indicates this is a fiat bank transfer address
/// </summary>
public record FiatUMAAddress
{
    public required string Username { get; init; }
    public required string Domain { get; init; }
    public string FullAddress => $"${Username}@{Domain}/fiat";
    
    public static FiatUMAAddress? Parse(string address)
    {
        if (string.IsNullOrWhiteSpace(address))
            return null;
            
        var cleanAddress = address.TrimStart('$');
        
        // Remove /fiat suffix if present
        if (cleanAddress.EndsWith("/fiat", StringComparison.OrdinalIgnoreCase))
            cleanAddress = cleanAddress[..^5];
            
        var parts = cleanAddress.Split('@');
        
        if (parts.Length != 2)
            return null;
            
        return new FiatUMAAddress
        {
            Username = parts[0],
            Domain = parts[1]
        };
    }
    
    public static bool IsValid(string address)
    {
        return Parse(address) != null;
    }
    
    public static bool IsFiatAddress(string address)
    {
        return address.Contains("/fiat", StringComparison.OrdinalIgnoreCase);
    }
}

/// <summary>
/// Bank account details for fiat transfers
/// </summary>
public record BankAccountDetails
{
    public required string AccountNumber { get; init; }
    public required string AccountHolder { get; init; }
    public required string BankName { get; init; }
    public required string BranchCode { get; init; }
    public required string SwiftBic { get; init; }
    public string? Iban { get; init; }
    public string? RoutingNumber { get; init; }
    public string AccountType { get; init; } = "PERSONAL_ACCOUNT";
    public string Country { get; init; } = "ZA";
}

/// <summary>
/// Fiat payout profile linked to a UMA address
/// This allows UMA addresses to resolve to bank account details
/// </summary>
public record FiatPayoutProfile
{
    public required string ProfileId { get; init; }
    public required string UmaAddress { get; init; }
    public required BankAccountDetails BankAccount { get; init; }
    public required List<string> SupportedCurrencies { get; init; }
    public bool IsVerified { get; init; }
    public bool IsActive { get; init; } = true;
    public DateTime CreatedAt { get; init; }
    public DateTime? UpdatedAt { get; init; }
}

/// <summary>
/// Fiat UMA payment request for bank transfers
/// </summary>
public record FiatUMAPaymentRequest
{
    public required string PaymentRequestId { get; init; }
    public required string ReceiverUma { get; init; }
    public required string SenderUma { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required BankAccountDetails BeneficiaryAccount { get; init; }
    public string? SourceVaultId { get; init; }
    public string? Reference { get; init; }
    public required string Status { get; init; }
    public required DateTime CreatedAt { get; init; }
    public DateTime? ExpiresAt { get; init; }
    public TravelRuleData? TravelRuleInfo { get; init; }
    public Dictionary<string, string>? Metadata { get; init; }
}

/// <summary>
/// Fiat payment execution input
/// </summary>
public record ExecuteFiatPaymentInput
{
    public required string PaymentRequestId { get; init; }
    public required string SenderUma { get; init; }
    public required string ReceiverUma { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public string? SourceVaultId { get; init; }
    public string? Reference { get; init; }
    public bool FlashSettle { get; init; } = true;
    public TravelRuleData? TravelRuleInfo { get; init; }
}

/// <summary>
/// Fiat payment execution result
/// </summary>
public record FiatPaymentResult
{
    public required string PaymentId { get; init; }
    public required string KoreId { get; init; }
    public required string Uetr { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string Status { get; init; }
    public string? TransferId { get; init; }
    public string? SwiftReference { get; init; }
    public DateTime? SettledAt { get; init; }
    public string? FailureReason { get; init; }
    public BankAccountDetails? BeneficiaryAccount { get; init; }
}

/// <summary>
/// Fiat transfer status
/// </summary>
public enum FiatTransferStatus
{
    Pending,
    Initiated,
    Processing,
    AwaitingApproval,
    Approved,
    Settled,
    Completed,
    Failed,
    Cancelled,
    Reversed
}

/// <summary>
/// Fiat settlement type
/// </summary>
public enum FiatSettlementType
{
    T0,      // Same day settlement
    T1,      // Next day settlement
    T2,      // T+2 settlement
    Instant, // Real-time settlement
    Flash    // Flash settlement via KoreNet
}

/// <summary>
/// Fiat UMA protocol constants
/// </summary>
public static class FiatUMAProtocol
{
    public const string Version = "1.0";
    public const string ProtocolPrefix = "uma-fiat";
    public const string AddressPrefix = "$";
    public const string FiatSuffix = "/fiat";
    public const int DefaultExpirySeconds = 86400; // 24 hours for fiat
    public const int MaxReferenceLength = 140;
    
    public static readonly List<string> SupportedCurrencies = new()
    {
        "ZAR", "USD", "EUR", "GBP", "CNY", "JPY", "CHF", "AUD", "CAD", "SGD"
    };
    
    public static readonly Dictionary<string, string> CurrencySymbols = new()
    {
        { "ZAR", "R" },
        { "USD", "$" },
        { "EUR", "EUR" },
        { "GBP", "GBP" },
        { "CNY", "CNY" },
        { "JPY", "JPY" },
        { "CHF", "CHF" },
        { "AUD", "A$" },
        { "CAD", "C$" },
        { "SGD", "S$" }
    };
}

/// <summary>
/// Fiat bank information for supported banks
/// </summary>
public record FiatBankInfo
{
    public required string BankCode { get; init; }
    public required string BankName { get; init; }
    public required string SwiftBic { get; init; }
    public required string Country { get; init; }
    public string? DefaultBranchCode { get; init; }
    public List<string> SupportedCurrencies { get; init; } = new();
}

/// <summary>
/// South African bank registry
/// </summary>
public static class SouthAfricanBanks
{
    public static readonly FiatBankInfo FNB = new()
    {
        BankCode = "FNB",
        BankName = "First National Bank",
        SwiftBic = "FIRNZAJJ",
        Country = "ZA",
        DefaultBranchCode = "250655",
        SupportedCurrencies = new() { "ZAR", "USD", "EUR", "GBP" }
    };
    
    public static readonly FiatBankInfo ABSA = new()
    {
        BankCode = "ABSA",
        BankName = "ABSA Bank",
        SwiftBic = "ABSAZAJJ",
        Country = "ZA",
        DefaultBranchCode = "632005",
        SupportedCurrencies = new() { "ZAR", "USD", "EUR", "GBP" }
    };
    
    public static readonly FiatBankInfo StandardBank = new()
    {
        BankCode = "SBSA",
        BankName = "Standard Bank",
        SwiftBic = "SBZAZAJJ",
        Country = "ZA",
        DefaultBranchCode = "051001",
        SupportedCurrencies = new() { "ZAR", "USD", "EUR", "GBP" }
    };
    
    public static readonly FiatBankInfo Nedbank = new()
    {
        BankCode = "NED",
        BankName = "Nedbank",
        SwiftBic = "NEDSZAJJ",
        Country = "ZA",
        DefaultBranchCode = "198765",
        SupportedCurrencies = new() { "ZAR", "USD", "EUR", "GBP" }
    };
    
    public static readonly FiatBankInfo Capitec = new()
    {
        BankCode = "CAP",
        BankName = "Capitec Bank",
        SwiftBic = "CABLZAJJ",
        Country = "ZA",
        DefaultBranchCode = "470010",
        SupportedCurrencies = new() { "ZAR" }
    };
    
    public static readonly FiatBankInfo Investec = new()
    {
        BankCode = "INV",
        BankName = "Investec Bank",
        SwiftBic = "IVESZAJJ",
        Country = "ZA",
        DefaultBranchCode = "580105",
        SupportedCurrencies = new() { "ZAR", "USD", "EUR", "GBP" }
    };
    
    public static FiatBankInfo? GetBySwiftCode(string swiftCode)
    {
        return swiftCode.ToUpperInvariant() switch
        {
            "FIRNZAJJ" => FNB,
            "ABSAZAJJ" => ABSA,
            "SBZAZAJJ" => StandardBank,
            "NEDSZAJJ" => Nedbank,
            "CABLZAJJ" => Capitec,
            "IVESZAJJ" or "IVESZAJJXXX" => Investec,
            _ => null
        };
    }
}

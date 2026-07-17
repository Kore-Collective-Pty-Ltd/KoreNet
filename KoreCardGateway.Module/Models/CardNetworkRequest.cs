namespace KoreCardGateway.Module.Models;

public class CardNetworkRequest
{
    public string TransactionId { get; set; } = string.Empty;
    public string CardNumber { get; set; } = string.Empty;
    public string ExpiryDate { get; set; } = string.Empty;
    public string CVV { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string MerchantId { get; set; } = string.Empty;
    public string MerchantName { get; set; } = string.Empty;
    public TransactionType Type { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
    
    // AI risk assessment properties
    public string? MerchantCategory { get; set; }
    public string? CardType { get; set; }
    public bool IsInternational { get; set; }
    public string? CustomerId { get; set; }
    public string? DeviceFingerprint { get; set; }
}

public enum TransactionType
{
    Authorization,
    Capture,
    Refund,
    Reversal,
    Void
}

public class CardNetworkResponse
{
    public bool Success { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public string AuthorizationCode { get; set; } = string.Empty;
    public string NetworkTransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public decimal ProcessedAmount { get; set; }
    public DateTime ProcessedAt { get; set; }
    public int ProcessingTimeMs { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
    public Dictionary<string, string> AdditionalData { get; set; } = new();
}

public class CardValidationRequest
{
    public string CardNumber { get; set; } = string.Empty;
    public string ExpiryDate { get; set; } = string.Empty;
    public string CVV { get; set; } = string.Empty;
}

public class CardValidationResponse
{
    public bool IsValid { get; set; }
    public string CardType { get; set; } = string.Empty;
    public string IssuerBank { get; set; } = string.Empty;
    public string IssuerCountry { get; set; } = string.Empty;
    public List<string> ValidationErrors { get; set; } = new();
}

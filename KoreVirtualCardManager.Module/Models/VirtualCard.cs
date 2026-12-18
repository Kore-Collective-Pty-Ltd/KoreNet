namespace KoreVirtualCardManager.Module.Models;

public class VirtualCard
{
    public string CardId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string CardNumber { get; set; } = string.Empty;
    public string CVV { get; set; } = string.Empty;
    public string ExpiryDate { get; set; } = string.Empty;
    public VirtualCardType CardType { get; set; }
    public CardStatus Status { get; set; }
    public decimal SpendingLimit { get; set; }
    public decimal AvailableBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime CreatedAt { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public List<string> AllowedMerchants { get; set; } = new();
    public List<string> BlockedMerchants { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public enum VirtualCardType
{
    Standard,
    Disposable,
    Corporate,
    Recurring
}

public enum CardStatus
{
    Active,
    Inactive,
    Suspended,
    Expired,
    Cancelled
}

public class CreateVirtualCardRequest
{
    public string UserId { get; set; } = string.Empty;
    public VirtualCardType CardType { get; set; }
    public decimal SpendingLimit { get; set; }
    public string Currency { get; set; } = "USD";
    public int? ExpiryHours { get; set; }
    public List<string>? AllowedMerchants { get; set; }
    public Dictionary<string, string>? Metadata { get; set; }
}

public class CreateVirtualCardResponse
{
    public bool Success { get; set; }
    public VirtualCard? Card { get; set; }
    public string Message { get; set; } = string.Empty;
}

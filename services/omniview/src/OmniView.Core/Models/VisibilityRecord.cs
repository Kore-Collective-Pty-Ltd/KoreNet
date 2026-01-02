namespace OmniView.Core.Models;

public sealed class VisibilityRecord
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string SourceSystem { get; set; } = string.Empty;  // e.g. KoreVault, BankWebhook
    public string VaultId { get; set; } = string.Empty;
    public string? BankAccountNumber { get; set; }
    public string? BankName { get; set; }
    public string? SwiftOrIban { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public DateTime TimestampUtc { get; set; }
    public string Direction { get; set; } = "Out"; // Out / In
    public string Status { get; set; } = "Pending"; // Pending / Posted / Visible / Error
    public string? ErrorCode { get; set; }
    public string? ErrorDescription { get; set; }
}

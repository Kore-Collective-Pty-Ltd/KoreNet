namespace OmniView.Core.Models;

public sealed class BeneficiaryRecord
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Name { get; set; } = string.Empty;
    public string? AccountNumber { get; set; }
    public string? BankName { get; set; }
    public string? SwiftOrIban { get; set; }
    public string? KoreId { get; set; }
    public string? Country { get; set; }
    public decimal TotalReceived { get; set; }
    public int TransactionCount { get; set; }
}

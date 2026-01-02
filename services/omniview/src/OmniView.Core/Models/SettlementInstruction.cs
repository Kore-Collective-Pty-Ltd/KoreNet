namespace OmniView.Core.Models;

/// <summary>
/// Standing Settlement Instruction / IBAN mapping.
/// In real life this would be persisted in SQL and curated.
/// </summary>
public sealed class SettlementInstruction
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string KoreId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public string? IbanTemplate { get; set; }
    public string? SwiftBic { get; set; }
    public string? LocalRoutingCode { get; set; } // e.g. sort code, branch code
    public string? AccountNumber { get; set; }
    public bool IsDefaultForBank { get; set; }
}

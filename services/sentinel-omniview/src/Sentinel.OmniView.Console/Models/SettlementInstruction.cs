namespace Sentinel.OmniView.Console.Models;

public sealed class SettlementInstruction
{
    public Guid Id { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public string? IbanTemplate { get; set; }
    public string? SwiftBic { get; set; }
    public string? LocalRoutingCode { get; set; }
    public string? AccountNumber { get; set; }
    public bool IsDefaultForBank { get; set; }
}

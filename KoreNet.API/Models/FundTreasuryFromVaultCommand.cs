namespace KoreNet.API.Models;

/// <summary>Debit an institutional vault and fund the operational Ethereum treasury hot wallet with USDT.</summary>
public sealed class FundTreasuryFromVaultCommand
{
    public string VaultId { get; set; } = string.Empty;
    public double Amount { get; set; }
    public string Asset { get; set; } = "USDT";
    public string[] Signers { get; set; } = Array.Empty<string>();
    public string? TreasuryAddress { get; set; }
    public string? CorrelationId { get; set; }
    public bool ApprovedExecution { get; set; } = true;
}

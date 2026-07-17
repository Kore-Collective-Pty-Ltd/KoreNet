namespace KoreNet.API.Models;

/// <summary>Debit an institutional vault and fund a whitelisted USDT wallet via OVEX.</summary>
public sealed class FundTreasuryFromVaultCommand
{
    public string VaultId { get; set; } = string.Empty;
    public double Amount { get; set; }
    public string Asset { get; set; } = "USDT";
    public string[] Signers { get; set; } = Array.Empty<string>();
    /// <summary>Whitelisted ERC20 destination. Falls back to configured sovereign payout wallet.</summary>
    public string? DestinationAddress { get; set; }
    /// <summary>Legacy alias for <see cref="DestinationAddress"/>.</summary>
    public string? TreasuryAddress { get; set; }
    public string? CorrelationId { get; set; }
    public bool ApprovedExecution { get; set; } = true;
}

namespace KoreNet.API.Models;

/// <summary>Sovereign LICK liquidity extraction with optional whitelisted ERC20 payout.</summary>
public sealed class LickExtractionCommand
{
    public string VaultId { get; set; } = string.Empty;
    public double Amount { get; set; }
    public string ExtractionType { get; set; } = string.Empty;
    public string[] Signers { get; set; } = Array.Empty<string>();
    public string Asset { get; set; } = "USDT";
    public string? DestinationAddress { get; set; }
    public string? DestinationLabel { get; set; }
    public string? WhitelistProofId { get; set; }
    public string? CorrelationId { get; set; }
}

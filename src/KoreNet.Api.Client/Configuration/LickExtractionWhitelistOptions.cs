namespace KoreNet.Api.Client.Configuration;

/// <summary>Configuration-bound whitelist entry for LICK extraction payout destinations.</summary>
public sealed class LickExtractionWhitelistEntryOptions
{
    public string Address { get; set; } = string.Empty;
    public string Network { get; set; } = "ERC20";
    public string Label { get; set; } = string.Empty;

    /// <summary>Institutional whitelist proof reference (override via env/Key Vault in production).</summary>
    public string ProofId { get; set; } = string.Empty;

    /// <summary>When set, ProofId is read from this environment variable at startup.</summary>
    public string? ProofIdEnvironmentVariable { get; set; }

    public bool IsActive { get; set; } = true;
}

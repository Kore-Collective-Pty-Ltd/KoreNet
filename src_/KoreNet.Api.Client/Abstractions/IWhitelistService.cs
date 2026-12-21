namespace KoreNet.Api.Client.Abstractions;

/// <summary>
/// Validates payout destinations against the institutional whitelist store.
/// </summary>
public interface IWhitelistService
{
    Task<WhitelistValidationResult> ValidateDestinationAsync(
        string destinationAddress,
        string assetNetwork,
        CancellationToken cancellationToken = default);
}

/// <summary>Result of whitelist validation for a payout destination.</summary>
public sealed record WhitelistValidationResult
{
    public required bool IsWhitelisted { get; init; }
    public string? WhitelistProofId { get; init; }
    public string? DestinationLabel { get; init; }
    public string? Error { get; init; }

    public static WhitelistValidationResult Approved(string proofId, string label) =>
        new() { IsWhitelisted = true, WhitelistProofId = proofId, DestinationLabel = label };

    public static WhitelistValidationResult Rejected(string error) =>
        new() { IsWhitelisted = false, Error = error };
}

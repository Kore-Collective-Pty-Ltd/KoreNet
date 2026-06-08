using KoreNet.Api.Client.Abstractions;
using KoreNet.Api.Client.Configuration;
using Microsoft.Extensions.Options;

namespace KoreNet.Api.Client.Whitelist;

/// <summary>
/// Whitelist service backed by <see cref="LickExtractionClientOptions.WhitelistEntries"/>.
/// Proof IDs may be supplied via environment variables (Key Vault injection) without embedding secrets in code.
/// </summary>
public sealed class ConfiguredWhitelistService : IWhitelistService
{
    private readonly InMemoryWhitelistService _inner;

    public ConfiguredWhitelistService(IOptions<LickExtractionClientOptions> options)
    {
        var entries = options.Value.WhitelistEntries
            .Where(e => e.IsActive && !string.IsNullOrWhiteSpace(e.Address))
            .Select(ResolveEntry)
            .ToList();

        _inner = new InMemoryWhitelistService(entries);
    }

    public Task<WhitelistValidationResult> ValidateDestinationAsync(
        string destinationAddress,
        string assetNetwork,
        CancellationToken cancellationToken = default) =>
        _inner.ValidateDestinationAsync(destinationAddress, assetNetwork, cancellationToken);

    private static InMemoryWhitelistService.WhitelistEntry ResolveEntry(LickExtractionWhitelistEntryOptions source)
    {
        var proofId = source.ProofId;
        if (string.IsNullOrWhiteSpace(proofId)
            && !string.IsNullOrWhiteSpace(source.ProofIdEnvironmentVariable))
        {
            proofId = Environment.GetEnvironmentVariable(source.ProofIdEnvironmentVariable) ?? string.Empty;
        }

        return new InMemoryWhitelistService.WhitelistEntry
        {
            Address = source.Address,
            Network = source.Network,
            Label = source.Label,
            ProofId = proofId,
            IsActive = source.IsActive
        };
    }
}

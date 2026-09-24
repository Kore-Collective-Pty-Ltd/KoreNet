using System.Collections.Concurrent;
using KoreNet.Api.Client.Abstractions;

namespace KoreNet.Api.Client.Whitelist;

/// <summary>
/// Thread-safe in-memory whitelist backed by a hash set.
/// Suitable for tests and edge deployments; production should use a DB-backed implementation.
/// </summary>
public sealed class InMemoryWhitelistService : IWhitelistService
{
    private readonly ConcurrentDictionary<string, WhitelistEntry> _entries = new(StringComparer.OrdinalIgnoreCase);

    public InMemoryWhitelistService(IEnumerable<WhitelistEntry>? seedEntries = null)
    {
        if (seedEntries == null)
            return;

        foreach (var entry in seedEntries)
            _entries[NormalizeAddress(entry.Address)] = entry;
    }

    public Task<WhitelistValidationResult> ValidateDestinationAsync(
        string destinationAddress,
        string assetNetwork,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();

        if (string.IsNullOrWhiteSpace(destinationAddress))
            return Task.FromResult(WhitelistValidationResult.Rejected("Destination address is required."));

        var key = NormalizeAddress(destinationAddress);
        if (!_entries.TryGetValue(key, out var entry) || !entry.IsActive)
            return Task.FromResult(WhitelistValidationResult.Rejected("Destination address is not whitelisted."));

        if (!string.Equals(entry.Network, assetNetwork, StringComparison.OrdinalIgnoreCase))
        {
            return Task.FromResult(
                WhitelistValidationResult.Rejected(
                    $"Destination is whitelisted for {entry.Network}, not {assetNetwork}."));
        }

        return Task.FromResult(WhitelistValidationResult.Approved(entry.ProofId, entry.Label));
    }

    public void Add(WhitelistEntry entry) =>
        _entries[NormalizeAddress(entry.Address)] = entry;

    private static string NormalizeAddress(string address) => address.Trim().ToLowerInvariant();

    public sealed record WhitelistEntry
    {
        public required string Address { get; init; }
        public required string Network { get; init; }
        public required string Label { get; init; }
        public required string ProofId { get; init; }
        public bool IsActive { get; init; } = true;
    }
}

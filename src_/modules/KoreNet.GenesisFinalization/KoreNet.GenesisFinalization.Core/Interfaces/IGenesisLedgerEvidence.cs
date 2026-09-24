namespace KoreNet.GenesisFinalization.Core.Interfaces;

/// <summary>
/// Supplies measured ledger evidence to the Genesis ledger sections.
/// Returns null when no evidence source is reachable, so callers fail closed.
/// </summary>
/// <remarks>
/// KoreNet's shadow ledger mirrors the counterparty side: an outbound payment is a debit
/// on KoreNet and appears there as the bank's credit. A debit/credit sum-parity check is
/// therefore NOT a validity test for this ledger and must never be asserted as one.
/// The source is not partitioned by ledger type, so evidence is ledger-wide.
/// </remarks>
public interface IGenesisLedgerEvidence
{
    Task<LedgerEvidence?> GetEvidenceAsync(CancellationToken ct = default);
}

/// <summary>
/// Measured facts about the shadow ledger. Every field is observed, never assumed.
/// </summary>
public sealed class LedgerEvidence
{
    public required int EntryCount { get; init; }

    /// <summary>Entries whose PreviousEntryHash resolves to no known EntryHash.</summary>
    public required int OrphanChainLinks { get; init; }

    public required int DuplicateEntryHashes { get; init; }

    /// <summary>SHA-256 over the ordered EntryHash sequence. Deterministic and reproducible.</summary>
    public required string Checksum { get; init; }

    public required string Source { get; init; }

    public required DateTime ObservedAtUtc { get; init; }

    public bool ChainIntact => EntryCount > 0
        && OrphanChainLinks == 0 && DuplicateEntryHashes == 0
        && !string.IsNullOrWhiteSpace(Source)
        && Checksum is { Length: 64 } && Checksum.All(Uri.IsHexDigit)
        && ObservedAtUtc != default && ObservedAtUtc.Kind == DateTimeKind.Utc;
}

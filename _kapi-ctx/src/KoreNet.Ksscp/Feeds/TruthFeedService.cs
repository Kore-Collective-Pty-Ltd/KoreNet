using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;

namespace KoreNet.Ksscp.Feeds;

/// <summary>Context the feed needs to attribute an observation correctly.</summary>
public sealed record TruthFeedContext
{
    public required string InstitutionId { get; init; }
    public required string SourceSystem { get; init; }
    public required EvidenceClass AuthorityClass { get; init; }
    public required string Jurisdiction { get; init; }
    /// <summary>Sender/institution signature material identifier — never the secret.</summary>
    public string? SignerIdentity { get; init; }
    public string? EvidencePointer { get; init; }
}

/// <summary>Outcome per entry — correlated or parked as uncorrelated.</summary>
public sealed record FeedSubmissionResult
{
    public required string Reference { get; init; }
    public required bool Correlated { get; init; }
    public string? KoreId { get; init; }
    public string? EvidenceId { get; init; }
}

/// <summary>
/// Spec §38–43 feed bindings — the live-feed side of the truth adapters. Parses a
/// statement/journal feed, correlates each entry to a canonical transaction
/// identity (UETR → end-to-end → instruction → journal reference order), and
/// submits only entries that resolve to a known KoreId. Uncorrelated entries are
/// returned, never guessed.
/// </summary>
public interface ITruthFeedService
{
    Task<IReadOnlyList<FeedSubmissionResult>> IngestStatementAsync(
        IReadOnlyList<StatementEntry> entries,
        TruthAdapterBase adapter,
        TruthFeedContext context,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class TruthFeedService : ITruthFeedService
{
    private readonly ICanonicalTransactionIdentityService _identity;

    public TruthFeedService(ICanonicalTransactionIdentityService identity) => _identity = identity;

    public async Task<IReadOnlyList<FeedSubmissionResult>> IngestStatementAsync(
        IReadOnlyList<StatementEntry> entries,
        TruthAdapterBase adapter,
        TruthFeedContext context,
        string correlationId,
        CancellationToken ct = default)
    {
        var results = new List<FeedSubmissionResult>();
        foreach (var entry in entries)
        {
            var koreId = await ResolveKoreIdAsync(entry, ct);
            if (koreId is null)
            {
                results.Add(new FeedSubmissionResult
                {
                    Reference = entry.Reference,
                    Correlated = false
                });
                continue;
            }

            var evidence = await adapter.SubmitAsync(new TruthObservation
            {
                KoreId = koreId,
                InstitutionId = context.InstitutionId,
                SourceSystem = context.SourceSystem,
                // Feed context is configured metadata, not independently authenticated source proof.
                // Retain as corroborating observation until an authorized verifier establishes provenance.
                AuthorityClass = EvidenceClass.H,
                ObservedState = adapter.Dimension == TruthDimension.BeneficiaryCredit &&
                    (entry.Direction != "C" || entry.Amount <= 0 || string.IsNullOrWhiteSpace(entry.AccountIdentifier))
                    ? EvidenceObservation.Absent : EvidenceObservation.Confirmed,
                ObservedAt = DateTimeOffset.UtcNow,
                Jurisdiction = context.Jurisdiction,
                Amount = entry.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                Currency = entry.Currency,
                Accounts = entry.AccountIdentifier,
                ReferenceId = entry.BankReference ?? entry.Reference,
                Uetr = entry.Uetr,
                SignerIdentity = context.SignerIdentity,
                EvidencePointer = context.EvidencePointer
            }, correlationId, ct);

            results.Add(new FeedSubmissionResult
            {
                Reference = entry.Reference,
                Correlated = true,
                KoreId = koreId,
                EvidenceId = evidence.EvidenceId
            });
        }
        return results;
    }

    /// <summary>Correlation order: UETR → EndToEndId → bank reference → reference.</summary>
    private async Task<string?> ResolveKoreIdAsync(StatementEntry entry, CancellationToken ct)
    {
        var matched = new HashSet<string>(StringComparer.Ordinal);
        foreach (var candidate in new[] { entry.Uetr, entry.EndToEndId, entry.BankReference, entry.Reference })
        {
            if (string.IsNullOrWhiteSpace(candidate))
                continue;
            var identity = await _identity.CorrelateAsync(candidate, ct);
            if (identity is not null)
                matched.Add(identity.KoreId);
        }
        // Never select one known identifier over a conflicting known identifier.
        return matched.Count == 1 ? matched.Single() : null;
    }
}

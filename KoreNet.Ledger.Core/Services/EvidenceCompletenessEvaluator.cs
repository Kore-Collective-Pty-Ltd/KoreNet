using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Ledger.Core.Services;

public sealed record EvidenceObservation
{
    public required string TransactionId { get; init; }
    public required string EvidenceType { get; init; }
    public required string EvidenceHash { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime TimestampUtc { get; init; }
}

public sealed record EvidenceCompletenessFinding
{
    public required string TransactionId { get; init; }
    public required IReadOnlyList<string> MissingEvidenceTypes { get; init; }
}

public sealed record EvidenceCompletenessProof
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public string EventType { get; init; } = "evidence.completeness.evaluated";
    public required DateTime PeriodStartUtc { get; init; }
    public required DateTime PeriodEndUtc { get; init; }
    public required int TotalTransactions { get; init; }
    public required int CompleteTransactions { get; init; }
    public required decimal CompletenessPercentage { get; init; }
    public required bool Passed { get; init; }
    public required decimal RequiredPercentage { get; init; }
    public required string BundleHash { get; init; }
    public required IReadOnlyList<EvidenceCompletenessFinding> Findings { get; init; }
}

public sealed class EvidenceCompletenessEvaluator
{
    public EvidenceCompletenessProof Evaluate(
        IReadOnlyCollection<string> transactionIds,
        IReadOnlyCollection<EvidenceObservation> observations,
        IReadOnlyCollection<string> requiredEvidenceTypes,
        DateTime periodStartUtc,
        DateTime periodEndUtc,
        decimal requiredPercentage,
        string correlationId,
        string causationId,
        DateTime evaluatedAtUtc)
    {
        ArgumentNullException.ThrowIfNull(transactionIds);
        ArgumentNullException.ThrowIfNull(observations);
        ArgumentNullException.ThrowIfNull(requiredEvidenceTypes);
        ValidateUtcRange(periodStartUtc, periodEndUtc, evaluatedAtUtc);
        ValidateIdentifier(correlationId, nameof(correlationId));
        ValidateIdentifier(causationId, nameof(causationId));
        if (requiredPercentage is < 0m or > 100m)
            throw new ArgumentOutOfRangeException(nameof(requiredPercentage));

        var required = requiredEvidenceTypes
            .Select(type => ValidateIdentifier(type, nameof(requiredEvidenceTypes)))
            .ToHashSet(StringComparer.Ordinal);
        if (required.Count == 0)
            throw new ArgumentException("At least one evidence type is required", nameof(requiredEvidenceTypes));
        var authoritativeTransactions = transactionIds
            .Select(id => ValidateIdentifier(id, nameof(transactionIds)))
            .ToHashSet(StringComparer.Ordinal);
        if (authoritativeTransactions.Count != transactionIds.Count)
            throw new ArgumentException("Authoritative transaction IDs must be unique", nameof(transactionIds));

        var periodObservations = observations
            .Where(item => item.TimestampUtc >= periodStartUtc && item.TimestampUtc < periodEndUtc)
            .ToList();
        foreach (var observation in periodObservations)
        {
            ValidateObservation(observation);
            if (!string.Equals(observation.CorrelationId, correlationId, StringComparison.Ordinal) ||
                !string.Equals(observation.CausationId, causationId, StringComparison.Ordinal))
                throw new InvalidOperationException(
                    $"Evidence observation context mismatch for transaction {observation.TransactionId}");
        }

        var evidenceByTransaction = new SortedDictionary<string, SortedDictionary<string, EvidenceObservation>>(
            authoritativeTransactions.ToDictionary(
                id => id,
                _ => new SortedDictionary<string, EvidenceObservation>(StringComparer.Ordinal),
                StringComparer.Ordinal),
            StringComparer.Ordinal);
        foreach (var observation in periodObservations)
        {
            if (!evidenceByTransaction.TryGetValue(observation.TransactionId, out var evidence))
                throw new InvalidOperationException($"Evidence references non-authoritative transaction {observation.TransactionId}");

            if (evidence.TryGetValue(observation.EvidenceType, out var existing)
                && (!string.Equals(existing.EvidenceHash, observation.EvidenceHash, StringComparison.Ordinal) ||
                    existing.TimestampUtc != observation.TimestampUtc))
            {
                throw new InvalidOperationException(
                    $"Conflicting evidence hashes for transaction {observation.TransactionId} and type {observation.EvidenceType}");
            }

            evidence[observation.EvidenceType] = observation;
        }

        var findings = evidenceByTransaction
            .Select(entry => new EvidenceCompletenessFinding
            {
                TransactionId = entry.Key,
                MissingEvidenceTypes = required
                    .Except(entry.Value.Keys, StringComparer.Ordinal)
                    .OrderBy(type => type, StringComparer.Ordinal)
                    .ToArray()
            })
            .Where(finding => finding.MissingEvidenceTypes.Count > 0)
            .ToArray();

        var total = evidenceByTransaction.Count;
        var complete = total - findings.Length;
        var percentage = total == 0 ? 0m : decimal.Round(complete * 100m / total, 4, MidpointRounding.AwayFromZero);

        return new EvidenceCompletenessProof
        {
            CorrelationId = correlationId,
            CausationId = causationId,
            TimestampUtc = evaluatedAtUtc,
            PeriodStartUtc = periodStartUtc,
            PeriodEndUtc = periodEndUtc,
            TotalTransactions = total,
            CompleteTransactions = complete,
            CompletenessPercentage = percentage,
            Passed = total > 0 && percentage >= requiredPercentage,
            RequiredPercentage = requiredPercentage,
            BundleHash = ComputeBundleHash(evidenceByTransaction),
            Findings = findings
        };
    }

    private static void ValidateUtcRange(DateTime start, DateTime end, DateTime evaluatedAt)
    {
        if (start.Kind != DateTimeKind.Utc || end.Kind != DateTimeKind.Utc || evaluatedAt.Kind != DateTimeKind.Utc)
            throw new ArgumentException("All timestamps must be UTC");
        if (start >= end)
            throw new ArgumentException("Period start must precede period end");
    }

    private static void ValidateObservation(EvidenceObservation observation)
    {
        ValidateIdentifier(observation.TransactionId, nameof(observation.TransactionId));
        ValidateIdentifier(observation.EvidenceType, nameof(observation.EvidenceType));
        ValidateIdentifier(observation.CorrelationId, nameof(observation.CorrelationId));
        ValidateIdentifier(observation.CausationId, nameof(observation.CausationId));
        if (observation.TimestampUtc.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Evidence timestamps must be UTC", nameof(observation));
        if (observation.EvidenceHash.Length != 64 || observation.EvidenceHash.Any(character => !Uri.IsHexDigit(character)))
            throw new ArgumentException("Evidence hashes must be 64-character SHA-256 hexadecimal values", nameof(observation));
    }

    private static string ValidateIdentifier(string value, string parameterName)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException("Value is required", parameterName);
        return value;
    }

    private static string ComputeBundleHash(
        IReadOnlyDictionary<string, SortedDictionary<string, EvidenceObservation>> evidenceByTransaction)
    {
        var canonical = string.Join(
            "\n",
            evidenceByTransaction.SelectMany(transaction =>
                transaction.Value.Select(evidence =>
                    $"{transaction.Key}|{evidence.Key}|{evidence.Value.EvidenceHash.ToUpperInvariant()}|" +
                    $"{evidence.Value.TimestampUtc:O}|{evidence.Value.CorrelationId}|{evidence.Value.CausationId}")));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }
}
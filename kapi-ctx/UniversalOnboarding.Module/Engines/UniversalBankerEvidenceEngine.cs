namespace UniversalOnboarding.Module.Engines;

public enum BankerEvidenceLevel { Authoritative, Strong, Supporting, Inferred, Unknown }

public sealed record BankerTransactionEvidence(
    string EvidenceId, string TenantId, string InstitutionRef, string TransactionId,
    string Dimension, string State, BankerEvidenceLevel Level, DateTime TimestampUtc,
    string Source, string System, string Jurisdiction, string EvidenceRef,
    string ContentHash, bool IntegrityVerified, string? SupersedesEvidenceId = null);

public sealed record BankerDimensionTruth(string Dimension, string State, bool Confirmed,
    BankerEvidenceLevel Confidence, IReadOnlyList<string> EvidenceIds,
    IReadOnlyList<string> Contradictions, IReadOnlyList<string> Questions);

public sealed record BankerTransactionTruth(string TransactionId,
    IReadOnlyList<BankerDimensionTruth> Dimensions, IReadOnlyList<BankerTransactionEvidence> Timeline);

public sealed class UniversalBankerEvidenceEngine
{
    private static readonly string[] Dimensions = ["Payment", "Settlement", "Beneficiary", "Reconciliation"];

    public BankerTransactionTruth Project(string tenantId, string transactionId,
        IReadOnlySet<string> authorizedInstitutions, IReadOnlySet<string> sharedEvidenceIds,
        IEnumerable<BankerTransactionEvidence> suppliedEvidence, DateTime now, TimeSpan maximumAge)
    {
        if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(transactionId) ||
            now.Kind != DateTimeKind.Utc || maximumAge <= TimeSpan.Zero)
            throw new ArgumentException("Tenant, canonical transaction, UTC time and positive freshness window are required.");
        var visible = suppliedEvidence.Where(evidence => evidence.TenantId == tenantId &&
            evidence.TransactionId == transactionId && authorizedInstitutions.Contains(evidence.InstitutionRef) &&
            sharedEvidenceIds.Contains(evidence.EvidenceId))
            .OrderBy(evidence => evidence.TimestampUtc).ThenBy(evidence => evidence.EvidenceId, StringComparer.Ordinal).ToArray();
        var truths = new List<BankerDimensionTruth>();
        foreach (var dimension in Dimensions)
        {
            var questions = new List<string>();
            var source = visible.Where(evidence => evidence.Dimension == dimension).ToArray();
            var duplicateConflicts = source.GroupBy(evidence => evidence.EvidenceId, StringComparer.Ordinal)
                .Where(group => group.Distinct().Count() > 1).Select(group => group.Key).ToArray();
            if (duplicateConflicts.Length > 0)
            {
                truths.Add(new BankerDimensionTruth(dimension, "UNKNOWN", false, BankerEvidenceLevel.Unknown,
                    [], duplicateConflicts, ["Conflicting records use the same evidence identifier."]));
                continue;
            }
            var usable = source.Distinct().Where(evidence => evidence.IntegrityVerified &&
                evidence.TimestampUtc.Kind == DateTimeKind.Utc && evidence.TimestampUtc <= now &&
                now - evidence.TimestampUtc <= maximumAge && !string.IsNullOrWhiteSpace(evidence.EvidenceId) &&
                !string.IsNullOrWhiteSpace(evidence.State) && !string.IsNullOrWhiteSpace(evidence.EvidenceRef) &&
                evidence.ContentHash.Length == 64 && evidence.ContentHash.All(Uri.IsHexDigit) &&
                !string.IsNullOrWhiteSpace(evidence.Source) && !string.IsNullOrWhiteSpace(evidence.System) &&
                !string.IsNullOrWhiteSpace(evidence.Jurisdiction) && Enum.IsDefined(evidence.Level)).ToArray();
            var current = usable.Where(evidence => !usable.Any(replacement =>
                replacement.SupersedesEvidenceId == evidence.EvidenceId &&
                replacement.Source == evidence.Source && replacement.InstitutionRef == evidence.InstitutionRef &&
                replacement.Level <= evidence.Level && replacement.TimestampUtc > evidence.TimestampUtc)).ToArray();
            if (usable.Length != source.Length) questions.Add("Some evidence is stale, future-dated, duplicated or unverified.");
            var eligible = current.Where(evidence => evidence.Level is not (BankerEvidenceLevel.Inferred or BankerEvidenceLevel.Unknown)).ToArray();
            if (eligible.Length == 0)
            {
                questions.Add($"No verified observed evidence establishes {dimension} state.");
                truths.Add(new BankerDimensionTruth(dimension, "UNKNOWN", false, BankerEvidenceLevel.Unknown,
                    [], [], questions));
                continue;
            }
            var strongestLevel = eligible.Min(evidence => evidence.Level);
            var strongest = eligible.Where(evidence => evidence.Level == strongestLevel).ToArray();
            var states = strongest.Select(evidence => evidence.State).Distinct(StringComparer.Ordinal).ToArray();
            var contradictions = current.Where(evidence => evidence.Level is BankerEvidenceLevel.Authoritative or BankerEvidenceLevel.Strong)
                .Select(evidence => evidence.State).Distinct(StringComparer.Ordinal).Count() > 1
                ? current.Where(evidence => evidence.Level is BankerEvidenceLevel.Authoritative or BankerEvidenceLevel.Strong)
                    .Select(evidence => evidence.EvidenceId).ToArray() : [];
            if (states.Length > 1 || contradictions.Length > 0)
            {
                questions.Add("Resolve conflicting bank or settlement evidence before asserting confirmation.");
                truths.Add(new BankerDimensionTruth(dimension, "UNKNOWN", false, BankerEvidenceLevel.Unknown,
                    strongest.Select(evidence => evidence.EvidenceId).ToArray(), contradictions, questions));
            }
            else
            {
                if (strongestLevel != BankerEvidenceLevel.Authoritative) questions.Add("Authoritative source confirmation is still required.");
                truths.Add(new BankerDimensionTruth(dimension, states[0], strongestLevel == BankerEvidenceLevel.Authoritative,
                    strongestLevel, strongest.Select(evidence => evidence.EvidenceId).ToArray(), [], questions));
            }
        }
        return new BankerTransactionTruth(transactionId, truths, visible);
    }
}
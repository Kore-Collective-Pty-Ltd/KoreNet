using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;

namespace KoreNet.Common.Krpt;

public sealed record SuppliedEventDigest(string TenantId, string SourceId, string EventId, string Sha256Digest);

public sealed class SuppliedEventDuplicateSnapshot
{
    public const int MaximumObservations = 10_000;
    public const int MaximumContextLength = 128;

    public string CorrelationId { get; }
    public string CausationId { get; }
    public DateTimeOffset TimestampUtc { get; }
    public bool CallerClaimsComplete { get; }
    public IReadOnlyList<SuppliedEventDigest> Observations { get; }

    public SuppliedEventDuplicateSnapshot(string correlationId, string causationId,
        DateTimeOffset timestampUtc, IEnumerable<SuppliedEventDigest> observations,
        bool callerClaimsComplete = false)
    {
        ValidateContext(correlationId);
        ValidateContext(causationId);
        if (timestampUtc == default || timestampUtc.Offset != TimeSpan.Zero)
            throw new ArgumentException("A non-default UTC observation timestamp is required.");
        if (observations is null)
            throw new ArgumentException("A supplied observation sequence is required.");

        var snapshot = new List<SuppliedEventDigest>();
        foreach (var observation in observations)
        {
            if (snapshot.Count == MaximumObservations)
                throw new ArgumentException("The supplied observation sequence exceeds its limit.");
            if (observation is null)
                throw new ArgumentException("A supplied observation is missing.");
            ValidateContext(observation.TenantId);
            ValidateContext(observation.SourceId);
            ValidateContext(observation.EventId);
            ValidateDigest(observation.Sha256Digest);
            snapshot.Add(observation);
        }

        CorrelationId = correlationId;
        CausationId = causationId;
        TimestampUtc = timestampUtc;
        CallerClaimsComplete = callerClaimsComplete;
        Observations = new ReadOnlyCollection<SuppliedEventDigest>(snapshot);
    }

    private static void ValidateContext(string value)
    {
        if (string.IsNullOrEmpty(value) || value.Length > MaximumContextLength || !IsAsciiAlphanumeric(value[0]))
            throw new ArgumentException("Context identifiers must be bounded ASCII tokens beginning with a letter or digit.");
        foreach (var character in value)
            if (!IsAsciiAlphanumeric(character) && character is not ('.' or '_' or ':' or '-'))
                throw new ArgumentException("Context identifiers contain unsupported characters.");
    }

    private static bool IsAsciiAlphanumeric(char character) =>
        character is >= 'a' and <= 'z' or >= 'A' and <= 'Z' or >= '0' and <= '9';

    private static void ValidateDigest(string digest)
    {
        if (digest is null || digest.Length != 64)
            throw new ArgumentException("A supplied SHA-256 digest must contain exactly 64 hexadecimal characters.");
        foreach (var character in digest)
            if (character is not (>= '0' and <= '9' or >= 'a' and <= 'f' or >= 'A' and <= 'F'))
                throw new ArgumentException("A supplied SHA-256 digest contains unsupported characters.");
    }
}

public sealed record SuppliedEventDuplicateResult(
    string CorrelationId,
    string CausationId,
    DateTimeOffset TimestampUtc,
    int ObservationCount,
    int ScopedIdentityCount,
    int DistinctScopedDigestCount,
    int RepeatObservationCount,
    int ConflictingIdentityCount,
    int AdditionalConflictingDigestCount,
    bool CallerClaimsComplete)
{
    public string EventType => "krpt.supplied-event-duplicates.assessed";
    public string EvidenceScope => "caller-supplied-unverified-snapshot-only";
    public string IdentityComparison => "ordinal-exact-tenant-source-event-id";
    public string DigestComparison => "sha256-hex-case-insensitive";
    public bool HasObservations => ObservationCount > 0;
    public bool SourceCompletenessVerified => false;
    public bool SourceAuthenticityVerified => false;
    public bool PayloadDigestVerified => false;
    public bool PersistentReplayProtection => false;
    public bool CanonicalSecurityAssertionVerified => false;
}

public static class SuppliedEventDuplicateDetector
{
    public static SuppliedEventDuplicateResult Detect(SuppliedEventDuplicateSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);

        var identities = new Dictionary<(string TenantId, string SourceId, string EventId), HashSet<string>>();
        var repeatCount = 0;
        var distinctDigestCount = 0;
        foreach (var observation in snapshot.Observations)
        {
            var identity = (observation.TenantId, observation.SourceId, observation.EventId);
            if (!identities.TryGetValue(identity, out var digests))
            {
                digests = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                identities.Add(identity, digests);
            }
            if (digests.Add(observation.Sha256Digest))
                distinctDigestCount++;
            else
                repeatCount++;
        }

        var conflictingIdentityCount = 0;
        foreach (var digests in identities.Values)
            if (digests.Count > 1)
                conflictingIdentityCount++;

        return new SuppliedEventDuplicateResult(snapshot.CorrelationId, snapshot.CausationId,
            snapshot.TimestampUtc, snapshot.Observations.Count, identities.Count, distinctDigestCount,
            repeatCount, conflictingIdentityCount, distinctDigestCount - identities.Count,
            snapshot.CallerClaimsComplete);
    }
}
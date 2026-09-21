using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;

namespace KoreNet.Common.Krpt;

public sealed record SuppliedRecoverySource(
    string SourceSystem, string TenantId, string EntityId, string SnapshotReference);

public sealed record SuppliedRecoveryEntry(string RelativePath, long SizeBytes, string Sha256);

public sealed record SuppliedRecoveryManifest(
    SuppliedRecoverySource Source, bool? Complete, IReadOnlyList<SuppliedRecoveryEntry> Entries);

public sealed record SuppliedRecoveryComparisonRequest(
    string CorrelationId, string? CausationId, DateTimeOffset EvaluatedAtUtc,
    string TenantId, string EntityId,
    SuppliedRecoveryManifest Before, SuppliedRecoveryManifest After);

public sealed record SuppliedRecoveryComparisonResult(
    string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    int BeforeCount, int AfterCount, int UnchangedCount, int MissingCount, int ExtraCount, int ChangedCount)
{
    public string EventType => "krpt.supplied-recovery.compared";
    public string Scope => "supplied-backup-file-manifest-comparison-prerequisite";
    public string Provenance => "caller-supplied-unverified";
    public string Comparison => "Ordinal case-sensitive portable relative paths; exact sizes and canonical lowercase SHA-256 text.";
    public bool SuppliedManifestsEqual => MissingCount == 0 && ExtraCount == 0 && ChangedCount == 0;
    public bool SourceAuthenticityVerified => false;
    public bool SourceCompletenessVerified => false;
    public bool FileContentsVerified => false;
    public bool RestorationVerified => false;
    public bool DisasterRecoveryVerified => false;
}

public sealed class SuppliedRecoveryComparisonException : ArgumentException
{
    public SuppliedRecoveryComparisonException() : base("Invalid supplied recovery comparison input.") { }
}

public static class SuppliedRecoveryComparison
{
    public const int MaxEntries = 10000;
    public const int MaxRelativePathLength = 1024;

    public static SuppliedRecoveryComparisonResult Compare(
        SuppliedRecoveryComparisonRequest request, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (request is null || !ValidToken(request.CorrelationId) ||
            (request.CausationId is not null && !ValidToken(request.CausationId)) ||
            !ValidToken(request.TenantId) || !ValidToken(request.EntityId) ||
            request.EvaluatedAtUtc == default || request.EvaluatedAtUtc.Offset != TimeSpan.Zero ||
            request.Before is null || request.After is null)
            throw new SuppliedRecoveryComparisonException();

        ValidateSource(request.Before.Source, request);
        ValidateSource(request.After.Source, request);
        if (string.Equals(request.Before.Source.SnapshotReference,
                request.After.Source.SnapshotReference, StringComparison.Ordinal))
            throw new SuppliedRecoveryComparisonException();

        var before = Index(request.Before, cancellationToken);
        var after = Index(request.After, cancellationToken);
        var missing = 0;
        var changed = 0;
        var unchanged = 0;
        foreach (var entry in before)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (!after.TryGetValue(entry.Key, out var observed))
                missing++;
            else if (entry.Value.SizeBytes != observed.SizeBytes ||
                !string.Equals(entry.Value.Sha256, observed.Sha256, StringComparison.Ordinal))
                changed++;
            else
                unchanged++;
        }

        cancellationToken.ThrowIfCancellationRequested();
        return new(request.CorrelationId, request.CausationId, request.EvaluatedAtUtc,
            before.Count, after.Count, unchanged, missing, after.Count - unchanged - changed, changed);
    }

    private static void ValidateSource(SuppliedRecoverySource source, SuppliedRecoveryComparisonRequest request)
    {
        if (source is null || !ValidToken(source.SourceSystem) || !ValidToken(source.SnapshotReference) ||
            !string.Equals(source.TenantId, request.TenantId, StringComparison.Ordinal) ||
            !string.Equals(source.EntityId, request.EntityId, StringComparison.Ordinal))
            throw new SuppliedRecoveryComparisonException();
    }

    private static Dictionary<string, SuppliedRecoveryEntry> Index(
        SuppliedRecoveryManifest manifest, CancellationToken cancellationToken)
    {
        if (manifest.Complete != true || manifest.Entries is null || manifest.Entries.Count > MaxEntries)
            throw new SuppliedRecoveryComparisonException();

        var entries = new Dictionary<string, SuppliedRecoveryEntry>(StringComparer.Ordinal);
        foreach (var entry in manifest.Entries)
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (entries.Count >= MaxEntries || entry is null || !ValidPath(entry.RelativePath) ||
                entry.SizeBytes < 0 || !ValidHash(entry.Sha256) || !entries.TryAdd(entry.RelativePath, entry))
                throw new SuppliedRecoveryComparisonException();
        }

            cancellationToken.ThrowIfCancellationRequested();
            var directoryPrefixes = entries.Keys.Select(path => path + "/").ToArray();
            Array.Sort(directoryPrefixes, StringComparer.Ordinal);
            for (var index = 1; index < directoryPrefixes.Length; index++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (directoryPrefixes[index].StartsWith(directoryPrefixes[index - 1], StringComparison.Ordinal))
                throw new SuppliedRecoveryComparisonException();
            }
        return entries;
    }

    private static bool ValidToken(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');

    private static bool ValidHash(string? value) => value is { Length: 64 } &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static bool ValidPath(string? value)
    {
        if (value is not { Length: > 0 and <= MaxRelativePathLength } ||
            !value.All(character => char.IsAsciiLetterOrDigit(character) || character is '/' or '-' or '_' or '.'))
            return false;
        foreach (var segment in value.Split('/'))
        {
            if (segment.Length is 0 or > 255 || segment is "." or ".." || segment.EndsWith('.'))
                return false;
            var stem = segment.Split('.')[0];
            if (stem.Equals("CON", StringComparison.OrdinalIgnoreCase) ||
                stem.Equals("PRN", StringComparison.OrdinalIgnoreCase) ||
                stem.Equals("AUX", StringComparison.OrdinalIgnoreCase) ||
                stem.Equals("NUL", StringComparison.OrdinalIgnoreCase) ||
                (stem.Length == 4 && stem[3] is >= '1' and <= '9' &&
                    (stem.StartsWith("COM", StringComparison.OrdinalIgnoreCase) ||
                     stem.StartsWith("LPT", StringComparison.OrdinalIgnoreCase))))
                return false;
        }
        return true;
    }
}
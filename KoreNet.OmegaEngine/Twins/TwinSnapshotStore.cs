using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.OmegaEngine.Twins;

/// <summary>
/// A snapshot loaded from the store: the twin snapshot itself plus the
/// provenance the file declared. <see cref="Source"/> is what the snapshot
/// file claims as its origin (e.g. "ULL-daily-extract"); it is reported
/// verbatim and never treated as verified.
/// </summary>
public sealed record StoredTwinSnapshot(
    string DomainId,
    TwinSnapshot Snapshot,
    string? Source);

/// <summary>
/// Where the twin endpoints get the authoritative-positions half of a
/// projection. Fail-closed by contract: a store that cannot produce a
/// snapshot for a domain answers null and accounts for the reason in
/// <see cref="LoadWarnings"/> — it never fabricates positions.
/// </summary>
public interface ITwinSnapshotStore
{
    /// <summary>
    /// The snapshot registered for <paramref name="domainId"/>, or null when
    /// the domain has no loaded snapshot. Matching is ordinal-ignore-case on
    /// the domain id.
    /// </summary>
    StoredTwinSnapshot? Get(string domainId);

    /// <summary>Every snapshot the store successfully loaded.</summary>
    IReadOnlyList<StoredTwinSnapshot> List();

    /// <summary>
    /// One entry per file the store had to skip or per structural problem it
    /// encountered (missing directory, unreadable file, duplicate domain).
    /// The count is the evidence that a partial snapshot set is not
    /// masquerading as a complete one.
    /// </summary>
    IReadOnlyList<string> LoadWarnings { get; }

    /// <summary>
    /// Discard the cached snapshot set and re-read the source. Called after
    /// snapshot files are dropped in or rotated so twins become projectable
    /// without a host restart.
    /// </summary>
    void Reload();
}

/// <summary>
/// File-backed <see cref="ITwinSnapshotStore"/>: loads one snapshot per twin
/// domain from every <c>*.json</c> file in a configured directory.
/// </summary>
/// <remarks>
/// Expected file shape:
/// <code>
/// { "domainId": "ledger", "snapshotId": "...", "asOf": "2026-11-14T00:00:00Z",
///   "source": "ULL-daily-extract", "positions": { "nostro-usd": 123.45 } }
/// </code>
/// Loading is lazy and cached — the directory is scanned on first access and
/// reused until <see cref="Reload"/>. Fail-closed throughout: a missing
/// directory is a warning, an undecodable file is skipped with a warning, a
/// snapshot with a blank/duplicate domainId or empty positions is skipped
/// with a warning (first file in ordinal name order wins a duplicate). The
/// store never throws on bad input.
/// </remarks>
public sealed class FileTwinSnapshotStore : ITwinSnapshotStore
{
    private static readonly JsonSerializerOptions SnapshotJson =
        new(JsonSerializerDefaults.Web);

    private readonly string _directory;
    private readonly object _gate = new();
    private volatile SnapshotCache? _cache;

    /// <summary>
    /// Create a store rooted at <paramref name="directory"/>. The path is
    /// used as given — the host resolves it against the content root before
    /// constructing the store, so the store never guesses at a base.
    /// </summary>
    public FileTwinSnapshotStore(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = directory;
    }

    /// <inheritdoc/>
    public IReadOnlyList<string> LoadWarnings => Snapshot().Warnings;

    /// <inheritdoc/>
    public StoredTwinSnapshot? Get(string domainId)
    {
        if (string.IsNullOrWhiteSpace(domainId))
            return null;
        return Snapshot().ByDomain.TryGetValue(domainId, out var snapshot) ? snapshot : null;
    }

    /// <inheritdoc/>
    public IReadOnlyList<StoredTwinSnapshot> List() => Snapshot().Snapshots;

    /// <inheritdoc/>
    public void Reload()
    {
        lock (_gate)
        {
            _cache = Load();
        }
    }

    private SnapshotCache Snapshot()
    {
        if (_cache is { } cached)
            return cached;
        lock (_gate)
        {
            return _cache ??= Load();
        }
    }

    /// <summary>
    /// Scan the directory and decode every snapshot file. Deterministic
    /// ordering: files are processed in ordinal file-name order so warnings
    /// and first-seen wins on duplicate domains are stable across runs.
    /// </summary>
    private SnapshotCache Load()
    {
        var warnings = new List<string>();
        var snapshots = new List<StoredTwinSnapshot>();
        var seenDomains = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        if (!Directory.Exists(_directory))
        {
            warnings.Add(
                $"twin snapshot directory '{_directory}' does not exist; no snapshots loaded");
            return SnapshotCache.Of(snapshots, warnings);
        }

        IEnumerable<string> files;
        try
        {
            files = Directory.EnumerateFiles(_directory, "*.json")
                .OrderBy(f => f, StringComparer.Ordinal)
                .ToList();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or ArgumentException or NotSupportedException
            or System.Security.SecurityException)
        {
            warnings.Add(
                $"twin snapshot directory '{_directory}' could not be enumerated ({ex.Message}); no snapshots loaded");
            return SnapshotCache.Of(snapshots, warnings);
        }

        foreach (var file in files)
        {
            var name = Path.GetFileName(file);
            SnapshotFile? decoded;
            try
            {
                decoded = JsonSerializer.Deserialize<SnapshotFile>(
                    File.ReadAllText(file), SnapshotJson);
            }
            catch (Exception ex) when (ex is JsonException or IOException
                or UnauthorizedAccessException or System.Security.SecurityException
                or NotSupportedException)
            {
                warnings.Add($"{name}: could not be decoded ({ex.Message}) — skipped");
                continue;
            }

            if (decoded is null || string.IsNullOrWhiteSpace(decoded.DomainId))
            {
                warnings.Add($"{name}: did not decode to a snapshot with a domainId — skipped");
                continue;
            }

            if (decoded.Positions is null || decoded.Positions.Count == 0)
            {
                warnings.Add($"{name}: snapshot '{decoded.DomainId}' carries no positions — skipped");
                continue;
            }

            if (!seenDomains.Add(decoded.DomainId))
            {
                warnings.Add(
                    $"{name}: duplicate domainId '{decoded.DomainId}' — first file wins, skipped");
                continue;
            }

            var snapshotId = string.IsNullOrWhiteSpace(decoded.SnapshotId)
                ? $"{decoded.DomainId}:{Path.GetFileNameWithoutExtension(name)}"
                : decoded.SnapshotId;

            snapshots.Add(new StoredTwinSnapshot(
                decoded.DomainId,
                new TwinSnapshot(
                    snapshotId,
                    decoded.AsOf ?? DateTimeOffset.MinValue,
                    new Dictionary<string, decimal>(decoded.Positions, StringComparer.Ordinal)),
                decoded.Source));
        }

        return SnapshotCache.Of(snapshots, warnings);
    }

    /// <summary>On-disk snapshot file shape.</summary>
    private sealed record SnapshotFile(
        [property: JsonPropertyName("domainId")] string? DomainId,
        [property: JsonPropertyName("snapshotId")] string? SnapshotId,
        [property: JsonPropertyName("asOf")] DateTimeOffset? AsOf,
        [property: JsonPropertyName("source")] string? Source,
        [property: JsonPropertyName("positions")] Dictionary<string, decimal>? Positions);

    /// <summary>
    /// The loaded snapshot set plus the warnings produced while loading it —
    /// one atomic snapshot so <see cref="List"/> and
    /// <see cref="LoadWarnings"/> can never disagree about which load they
    /// describe.
    /// </summary>
    private sealed record SnapshotCache(
        IReadOnlyList<StoredTwinSnapshot> Snapshots,
        IReadOnlyDictionary<string, StoredTwinSnapshot> ByDomain,
        IReadOnlyList<string> Warnings)
    {
        public static SnapshotCache Of(
            List<StoredTwinSnapshot> snapshots, List<string> warnings) =>
            new(snapshots,
                snapshots.ToDictionary(s => s.DomainId, StringComparer.OrdinalIgnoreCase),
                warnings);
    }
}

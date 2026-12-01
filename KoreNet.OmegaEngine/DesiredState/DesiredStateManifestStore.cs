using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The manifest half of the DSM pipeline: where
/// <see cref="DesiredStateEvaluator"/> gets the
/// <see cref="DesiredStateManifest"/> it evaluates a snapshot against.
/// </summary>
/// <remarks>
/// Implementations must be fail-closed: a store that cannot produce a
/// manifest answers null from <see cref="Get"/> and accounts for the reason in
/// <see cref="LoadWarnings"/> — it never fabricates a manifest and never
/// throws on malformed input.
/// </remarks>
public interface IDesiredStateManifestStore
{
    /// <summary>
    /// The manifest registered under <paramref name="manifestId"/>, or null
    /// when the id is unknown (or blank). Matching is ordinal — manifest ids
    /// are identifiers, not display strings.
    /// </summary>
    DesiredStateManifest? Get(string manifestId);

    /// <summary>Every manifest the store successfully loaded.</summary>
    IReadOnlyList<DesiredStateManifest> List();

    /// <summary>
    /// One entry per manifest the store had to skip or per structural problem
    /// it encountered (missing directory, unreadable file, duplicate id). The
    /// count is the evidence that a partial manifest set is not masquerading
    /// as a complete one.
    /// </summary>
    IReadOnlyList<string> LoadWarnings { get; }

    /// <summary>
    /// Discard the cached manifest set and re-read the source. Called after
    /// manifests are dropped in or rotated so convergence becomes evaluable
    /// without a host restart.
    /// </summary>
    void Reload();
}

/// <summary>
/// File-backed <see cref="IDesiredStateManifestStore"/>: loads
/// <see cref="DesiredStateManifest"/> records from every
/// <c>*.json</c> file in a configured directory.
/// </summary>
/// <remarks>
/// Loading is lazy and cached — the directory is scanned on first access and
/// the snapshot is reused until <see cref="Reload"/> is called. Fail-closed
/// throughout: a missing directory is a warning, an undecodable file is
/// skipped with a warning, and a decoded manifest whose
/// <see cref="DesiredStateManifest.ManifestId"/> is blank or duplicates an
/// already-loaded id is skipped with a warning. The store never throws on bad
/// input; the warning list is how partial loads surface.
/// </remarks>
public sealed class FileDesiredStateManifestStore : IDesiredStateManifestStore
{
    /// <summary>
    /// Web-default (case-insensitive, camelCase) options. The
    /// <see cref="JsonStringEnumConverter"/> attributes on
    /// <see cref="DesiredStateScope"/> and <see cref="DesiredComponentKind"/>
    /// are honoured automatically, so manifests spell enum values as names
    /// ("Workload", "Deployment") exactly as they appear in canonical JSON.
    /// </summary>
    private static readonly JsonSerializerOptions ManifestJson =
        new(JsonSerializerDefaults.Web);

    private readonly string _directory;
    private readonly object _gate = new();
    private volatile ManifestCache? _cache;

    /// <summary>
    /// Create a store rooted at <paramref name="directory"/>. The path is
    /// used as given — the host resolves it against the content root before
    /// constructing the store, so the store never guesses at a base.
    /// </summary>
    public FileDesiredStateManifestStore(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = directory;
    }

    /// <inheritdoc/>
    public IReadOnlyList<string> LoadWarnings => Snapshot().Warnings;

    /// <inheritdoc/>
    public DesiredStateManifest? Get(string manifestId)
    {
        if (string.IsNullOrWhiteSpace(manifestId))
        {
            return null;
        }

        return Snapshot().ById.TryGetValue(manifestId, out var manifest) ? manifest : null;
    }

    /// <inheritdoc/>
    public IReadOnlyList<DesiredStateManifest> List() => Snapshot().Manifests;

    /// <inheritdoc/>
    public void Reload()
    {
        lock (_gate)
        {
            _cache = Load();
        }
    }

    /// <summary>
    /// Return the cached manifest set, building it on first access. The
    /// double-checked lock keeps the common path allocation-free while a
    /// cold start loads exactly once under contention.
    /// </summary>
    private ManifestCache Snapshot()
    {
        if (_cache is { } cached)
        {
            return cached;
        }

        lock (_gate)
        {
            return _cache ??= Load();
        }
    }

    /// <summary>
    /// Scan the directory and decode every manifest. Deterministic ordering:
    /// files are processed in ordinal file-name order so warnings and first-
    /// seen wins on duplicate ids are stable across runs.
    /// </summary>
    private ManifestCache Load()
    {
        var warnings = new List<string>();
        var manifests = new List<DesiredStateManifest>();
        var seenIds = new HashSet<string>(StringComparer.Ordinal);

        if (!Directory.Exists(_directory))
        {
            warnings.Add(
                $"manifest directory '{_directory}' does not exist; no manifests loaded");
            return ManifestCache.Of(manifests, warnings);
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
                $"manifest directory '{_directory}' could not be enumerated ({ex.Message}); no manifests loaded");
            return ManifestCache.Of(manifests, warnings);
        }

        foreach (var file in files)
        {
            var name = Path.GetFileName(file);
            DesiredStateManifest? manifest;
            try
            {
                manifest = JsonSerializer.Deserialize<DesiredStateManifest>(
                    File.ReadAllText(file), ManifestJson);
            }
            catch (Exception ex) when (ex is JsonException or IOException
                or UnauthorizedAccessException or System.Security.SecurityException
                or NotSupportedException)
            {
                warnings.Add($"{name}: could not be decoded ({ex.Message}) — skipped");
                continue;
            }

            if (manifest is null || string.IsNullOrWhiteSpace(manifest.ManifestId))
            {
                warnings.Add($"{name}: did not decode to a manifest with a manifestId — skipped");
                continue;
            }

            if (!seenIds.Add(manifest.ManifestId))
            {
                warnings.Add(
                    $"{name}: duplicate manifestId '{manifest.ManifestId}' — first file wins, skipped");
                continue;
            }

            manifests.Add(manifest);
        }

        return ManifestCache.Of(manifests, warnings);
    }

    /// <summary>
    /// The loaded manifest set plus the warnings produced while loading it —
    /// one atomic snapshot so <see cref="List"/> and
    /// <see cref="LoadWarnings"/> can never disagree about which load they
    /// describe.
    /// </summary>
    private sealed record ManifestCache(
        IReadOnlyList<DesiredStateManifest> Manifests,
        IReadOnlyDictionary<string, DesiredStateManifest> ById,
        IReadOnlyList<string> Warnings)
    {
        public static ManifestCache Of(
            List<DesiredStateManifest> manifests, List<string> warnings) =>
            new(manifests,
                manifests.ToDictionary(m => m.ManifestId, StringComparer.Ordinal),
                warnings);
    }
}

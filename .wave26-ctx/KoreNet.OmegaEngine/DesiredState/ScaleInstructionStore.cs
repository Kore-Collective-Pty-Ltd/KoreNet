using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The instruction half of the scale-control pipeline: where
/// <see cref="ScaleInstructionReconciler"/> gets the durable human
/// scale-down instructions it reconciles approved targets against.
/// </summary>
/// <remarks>
/// Implementations must be fail-closed: a store that cannot produce an
/// instruction answers null from <see cref="Get"/> and accounts for the
/// reason in <see cref="LoadWarnings"/> — it never fabricates an instruction
/// and never throws on malformed input. An invalid instruction is dropped at
/// load: validation failure means "no instruction", not "partial authority".
/// </remarks>
public interface IScaleInstructionStore
{
    /// <summary>
    /// The instruction registered under <paramref name="instructionId"/>, or
    /// null when the id is unknown (or blank). Matching is ordinal.
    /// </summary>
    ScaleDownInstruction? Get(string instructionId);

    /// <summary>Every instruction the store loaded AND validated.</summary>
    IReadOnlyList<ScaleDownInstruction> List();

    /// <summary>
    /// One entry per instruction file the store had to skip (undecodable,
    /// failing <see cref="ScaleInstructionValidator"/>, duplicate id) or per
    /// structural problem encountered (missing directory, unreadable file).
    /// The count is the evidence that a partial instruction set is not
    /// masquerading as a complete one.
    /// </summary>
    IReadOnlyList<string> LoadWarnings { get; }

    /// <summary>
    /// Discard the cached instruction set and re-read the source. Called
    /// after instructions are issued, restored or rotated so reconcile picks
    /// them up without a host restart.
    /// </summary>
    void Reload();
}

/// <summary>
/// File-backed <see cref="IScaleInstructionStore"/>: loads and validates
/// <see cref="ScaleDownInstruction"/> records from every <c>*.json</c> file
/// in a configured directory (repository:
/// <c>config/scale-control/instructions/</c>).
/// </summary>
/// <remarks>
/// Loading is lazy and cached — the directory is scanned on first access and
/// reused until <see cref="Reload"/> is called. Fail-closed throughout: a
/// missing directory is a warning, an undecodable file is skipped with a
/// warning, and a decoded instruction that fails
/// <see cref="ScaleInstructionValidator"/> (missing identity, authority or
/// scope) or duplicates an already-loaded id is skipped with a warning. The
/// store never throws on bad input; the warning list is how partial loads
/// surface.
/// </remarks>
public sealed class FileScaleInstructionStore : IScaleInstructionStore
{
    /// <summary>
    /// Web-default (case-insensitive, camelCase) options matching
    /// <see cref="FileDesiredStateManifestStore"/>. The
    /// <see cref="JsonStringEnumConverter"/> attributes on
    /// <see cref="ScaleInstructionScopeKind"/> and
    /// <see cref="ScaleInstructionLifecycle"/> are honoured automatically.
    /// </summary>
    private static readonly JsonSerializerOptions InstructionJson =
        new(JsonSerializerDefaults.Web);

    private readonly string _directory;
    private readonly object _gate = new();
    private volatile InstructionCache? _cache;

    /// <summary>
    /// Create a store rooted at <paramref name="directory"/>. The path is
    /// used as given — the host resolves it against the content root before
    /// constructing the store, so the store never guesses at a base.
    /// </summary>
    public FileScaleInstructionStore(string directory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(directory);
        _directory = directory;
    }

    /// <inheritdoc/>
    public IReadOnlyList<string> LoadWarnings => Snapshot().Warnings;

    /// <inheritdoc/>
    public ScaleDownInstruction? Get(string instructionId)
    {
        if (string.IsNullOrWhiteSpace(instructionId))
        {
            return null;
        }

        return Snapshot().ById.TryGetValue(instructionId, out var instruction)
            ? instruction
            : null;
    }

    /// <inheritdoc/>
    public IReadOnlyList<ScaleDownInstruction> List() => Snapshot().Instructions;

    /// <inheritdoc/>
    public void Reload()
    {
        lock (_gate)
        {
            _cache = Load();
        }
    }

    /// <summary>
    /// Return the cached instruction set, building it on first access. The
    /// double-checked lock keeps the common path allocation-free while a
    /// cold start loads exactly once under contention.
    /// </summary>
    private InstructionCache Snapshot()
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
    /// Scan the directory, decode and validate every instruction.
    /// Deterministic ordering: files are processed in ordinal file-name
    /// order so warnings and first-seen wins on duplicate ids are stable
    /// across runs.
    /// </summary>
    private InstructionCache Load()
    {
        var warnings = new List<string>();
        var instructions = new List<ScaleDownInstruction>();
        var seenIds = new HashSet<string>(StringComparer.Ordinal);

        if (!Directory.Exists(_directory))
        {
            warnings.Add(
                $"instruction directory '{_directory}' does not exist; no instructions loaded");
            return InstructionCache.Of(instructions, warnings);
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
                $"instruction directory '{_directory}' could not be enumerated ({ex.Message}); no instructions loaded");
            return InstructionCache.Of(instructions, warnings);
        }

        foreach (var file in files)
        {
            var name = Path.GetFileName(file);
            ScaleDownInstruction? instruction;
            try
            {
                instruction = JsonSerializer.Deserialize<ScaleDownInstruction>(
                    File.ReadAllText(file), InstructionJson);
            }
            catch (Exception ex) when (ex is JsonException or IOException
                or UnauthorizedAccessException or System.Security.SecurityException
                or NotSupportedException)
            {
                warnings.Add($"{name}: could not be decoded ({ex.Message}) — skipped");
                continue;
            }

            var violations = ScaleInstructionValidator.Validate(instruction);
            if (violations.Count > 0)
            {
                warnings.Add(
                    $"{name}: invalid scale-down instruction ({string.Join("; ", violations)}) — skipped");
                continue;
            }

            if (!seenIds.Add(instruction!.InstructionId))
            {
                warnings.Add(
                    $"{name}: duplicate instructionId '{instruction.InstructionId}' — first file wins, skipped");
                continue;
            }

            instructions.Add(instruction);
        }

        return InstructionCache.Of(instructions, warnings);
    }

    /// <summary>
    /// The loaded instruction set plus the warnings produced while loading
    /// it — one atomic snapshot so <see cref="List"/> and
    /// <see cref="LoadWarnings"/> can never disagree about which load they
    /// describe.
    /// </summary>
    private sealed record InstructionCache(
        IReadOnlyList<ScaleDownInstruction> Instructions,
        IReadOnlyDictionary<string, ScaleDownInstruction> ById,
        IReadOnlyList<string> Warnings)
    {
        public static InstructionCache Of(
            List<ScaleDownInstruction> instructions, List<string> warnings) =>
            new(instructions,
                instructions.ToDictionary(i => i.InstructionId, StringComparer.Ordinal),
                warnings);
    }
}

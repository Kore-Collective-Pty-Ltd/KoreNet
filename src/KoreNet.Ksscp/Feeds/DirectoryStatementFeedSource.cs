using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;

namespace KoreNet.Ksscp.Feeds;

/// <summary>Outcome of one feed sweep.</summary>
public sealed record FeedSweepResult
{
    public required int FilesProcessed { get; init; }
    public required int EntriesSubmitted { get; init; }
    public required int EntriesUncorrelated { get; init; }
    public required IReadOnlyList<string> FailedFiles { get; init; }
    public required IReadOnlyList<FeedSubmissionResult> Submissions { get; init; }
}

/// <summary>
/// Spec §39/§44 feed wiring — watches a bank statement drop directory (the SFTP
/// landing zone the edge collector populates), parses each file by extension
/// (.mta/.sta/.940 → MT940; .xml → camt.052-054), submits every entry through
/// <see cref="ITruthFeedService"/> into the given truth adapter, then archives the
/// file. A file that cannot be parsed is moved to a <c>failed/</c> subdirectory —
/// never silently dropped, never partially counted.
/// </summary>
public sealed class DirectoryStatementFeedSource
{
    private static readonly HashSet<string> Mt940Extensions =
        new(StringComparer.OrdinalIgnoreCase) { ".mta", ".sta", ".940", ".mt940" };

    private readonly string _watchDir;
    private readonly string _archiveDir;
    private readonly string _failedDir;
    private readonly ITruthFeedService _feeds;
    private readonly TruthAdapterBase _adapter;
    private readonly TruthFeedContext _context;

    public DirectoryStatementFeedSource(
        string watchDir, TruthAdapterBase adapter, ITruthFeedService feeds,
        TruthFeedContext context)
    {
        _watchDir = watchDir;
        _archiveDir = Path.Combine(watchDir, "archive");
        _failedDir = Path.Combine(watchDir, "failed");
        _adapter = adapter;
        _feeds = feeds;
        _context = context;
        Directory.CreateDirectory(watchDir);
        Directory.CreateDirectory(_archiveDir);
        Directory.CreateDirectory(_failedDir);
    }

    public async Task<FeedSweepResult> SweepOnceAsync(string correlationId, CancellationToken ct = default)
    {
        var submissions = new List<FeedSubmissionResult>();
        var failed = new List<string>();
        var filesProcessed = 0;

        foreach (var file in Directory.EnumerateFiles(_watchDir)
                     .Where(f => !f.Contains(Path.DirectorySeparatorChar + "archive")
                              && !f.Contains(Path.DirectorySeparatorChar + "failed"))
                     .Where(f => Path.GetDirectoryName(f) == _watchDir))
        {
            ct.ThrowIfCancellationRequested();
            var name = Path.GetFileName(file);
            try
            {
                var entries = ParseFile(file);
                if (entries.Count == 0)
                {
                    failed.Add(name);
                    Move(file, _failedDir);
                    continue;
                }
                var results = await _feeds.IngestStatementAsync(
                    entries, _adapter, _context, correlationId, ct);
                submissions.AddRange(results);
                filesProcessed++;
                Move(file, _archiveDir);
            }
            catch (Exception)
            {
                failed.Add(name);
                Move(file, _failedDir);
            }
        }

        return new FeedSweepResult
        {
            FilesProcessed = filesProcessed,
            EntriesSubmitted = submissions.Count(s => s.Correlated),
            EntriesUncorrelated = submissions.Count(s => !s.Correlated),
            FailedFiles = failed,
            Submissions = submissions
        };
    }

    internal static IReadOnlyList<StatementEntry> ParseFile(string path)
    {
        var content = File.ReadAllText(path);
        return Path.GetExtension(path) switch
        {
            var ext when Mt940Extensions.Contains(ext) => Mt940StatementParser.Parse(content),
            ".xml" => CamtStatementParser.Parse(content),
            _ => throw new FormatException($"Unsupported statement format: {path}")
        };
    }

    private static void Move(string source, string targetDir)
    {
        var dest = Path.Combine(targetDir,
            $"{Path.GetFileNameWithoutExtension(source)}-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}{Path.GetExtension(source)}");
        File.Move(source, dest, overwrite: true);
    }
}

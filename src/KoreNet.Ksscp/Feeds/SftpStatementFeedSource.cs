using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;
using Renci.SshNet;
using Renci.SshNet.Sftp;

namespace KoreNet.Ksscp.Feeds;

/// <summary>Configuration for one bank statement SFTP landing zone.</summary>
public sealed record SftpFeedConfig
{
    /// <summary>SFTP host. Must be the bank's host — self-referential KoreNet hosts are refused.</summary>
    public required string Host { get; init; }
    public int Port { get; init; } = 22;
    public required string Username { get; init; }
    /// <summary>Path to the PEM/OpenSSH private key used for authentication. Never inline the key.</summary>
    public required string PrivateKeyPath { get; init; }
    /// <summary>Remote directory holding newly delivered statement files.</summary>
    public required string RemoteWatchDirectory { get; init; }
    /// <summary>
    /// Expected SHA-256 host-key fingerprint (base64, no colons). When set, a
    /// mismatched host key aborts the sweep — the feed fails closed rather than
    /// trusting a substituted endpoint.
    /// </summary>
    public string? HostKeyFingerprintSha256 { get; init; }
    /// <summary>Bank identifier stamped on every emitted observation.</summary>
    public required string BankId { get; init; }
}

/// <summary>
/// Spec §38–43 feed wiring for bank-managed SFTP channels — pulls statement files
/// (MT940 / camt.052–054) from a remote drop directory, parses and submits each
/// entry through <see cref="ITruthFeedService"/> into the given truth adapter,
/// then moves the remote file to a sibling <c>archive/</c> directory. Unparseable
/// files land in <c>failed/</c>; nothing is silently dropped. This is a
/// read/transport path only — it never issues bank instructions.
/// </summary>
public sealed class SftpStatementFeedSource : IDisposable
{
    private readonly SftpFeedConfig _config;
    private readonly ISftpFileSystem _client;
    private readonly ITruthFeedService _feeds;
    private readonly TruthAdapterBase _adapter;
    private readonly TruthFeedContext _context;
    private readonly bool _ownsClient;
    private bool _connected;

    /// <summary>Production path — builds and owns a pinned SftpClient.</summary>
    public SftpStatementFeedSource(
        SftpFeedConfig config, TruthAdapterBase adapter,
        ITruthFeedService feeds, TruthFeedContext context)
        : this(config, new SftpClientAdapter(CreateClient(config)), adapter, feeds, context, ownsClient: true)
    {
    }

    /// <summary>Test/di path — caller supplies the filesystem (e.g. a fake).</summary>
    public SftpStatementFeedSource(
        SftpFeedConfig config, ISftpFileSystem client, TruthAdapterBase adapter,
        ITruthFeedService feeds, TruthFeedContext context)
        : this(config, client, adapter, feeds, context, ownsClient: false)
    {
    }

    private SftpStatementFeedSource(
        SftpFeedConfig config, ISftpFileSystem client, TruthAdapterBase adapter,
        ITruthFeedService feeds, TruthFeedContext context, bool ownsClient)
    {
        _config = config;
        _client = client;
        _adapter = adapter;
        _feeds = feeds;
        _context = context;
        _ownsClient = ownsClient;
    }

    public async Task<FeedSweepResult> SweepOnceAsync(string correlationId, CancellationToken ct = default)
    {
        EnsureConnected();

        var submissions = new List<FeedSubmissionResult>();
        var failed = new List<string>();
        var filesProcessed = 0;
        var watch = _config.RemoteWatchDirectory.TrimEnd('/');

        foreach (var name in _client.ListFileNames(watch))
        {
            ct.ThrowIfCancellationRequested();

            var remotePath = $"{watch}/{name}";
            var localPath = Path.Combine(Path.GetTempPath(), $"ksscp-feed-{Guid.NewGuid():N}-{name}");
            try
            {
                using (var fs = File.Create(localPath))
                    _client.DownloadFile(remotePath, fs);

                var entries = DirectoryStatementFeedSource.ParseFile(localPath);
                if (entries.Count == 0)
                {
                    failed.Add(name);
                    RemoteMove(remotePath, $"{watch}/failed");
                    continue;
                }
                var results = await _feeds.IngestStatementAsync(
                    entries, _adapter, _context, correlationId, ct);
                submissions.AddRange(results);
                filesProcessed++;
                RemoteMove(remotePath, $"{watch}/archive");
            }
            catch (Exception)
            {
                failed.Add(name);
                RemoteMove(remotePath, $"{watch}/failed");
            }
            finally
            {
                if (File.Exists(localPath)) File.Delete(localPath);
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

    private void EnsureConnected()
    {
        if (_connected) return;
        _client.Connect();
        _connected = true;
    }

    private void RemoteMove(string sourcePath, string targetDir)
    {
        try
        {
            if (!_client.Exists(targetDir))
                _client.CreateDirectory(targetDir);
            var name = Path.GetFileName(sourcePath);
            var stamped = $"{Path.GetFileNameWithoutExtension(name)}-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}{Path.GetExtension(name)}";
            _client.RenameFile(sourcePath, $"{targetDir}/{stamped}");
        }
        catch (Exception)
        {
            // A file that cannot be archived stays in the watch directory and is
            // retried next sweep — it is never deleted here.
        }
    }

    private static SftpClient CreateClient(SftpFeedConfig config)
    {
        if (IsSelfReferential(config.Host))
            throw new InvalidOperationException(
                $"SFTP feed host '{config.Host}' resolves to KoreNet — bank statement feeds must terminate at the bank's endpoint.");

        using var keyStream = File.OpenRead(config.PrivateKeyPath);
        var key = new PrivateKeyFile(keyStream);
        var client = new SftpClient(config.Host, config.Port, config.Username, key);

        var expected = config.HostKeyFingerprintSha256?.Replace(":", "").Trim();
        if (!string.IsNullOrEmpty(expected))
        {
            client.HostKeyReceived += (_, e) =>
            {
                var actual = Convert.ToHexString(
                    System.Security.Cryptography.SHA256.HashData(e.HostKey));
                if (!actual.Equals(expected, StringComparison.OrdinalIgnoreCase))
                    e.CanTrust = false;
            };
        }
        return client;
    }

    private static bool IsSelfReferential(string host)
    {
        var h = host.Trim().ToLowerInvariant();
        return h is "localhost" or "127.0.0.1" or "::1"
            || h.EndsWith(".korenet.cloud", StringComparison.Ordinal)
            || h.EndsWith(".korenet.vip", StringComparison.Ordinal)
            || h.EndsWith(".korenet.svc", StringComparison.Ordinal)
            || h.EndsWith(".internal", StringComparison.Ordinal);
    }

    public void Dispose()
    {
        if (_ownsClient && _client is IDisposable d)
            d.Dispose();
    }
}

/// <summary>Narrow remote-filesystem seam the feed source consumes.</summary>
public interface ISftpFileSystem
{
    void Connect();
    /// <summary>Regular-file names directly inside <paramref name="directory"/> — directories excluded.</summary>
    IReadOnlyList<string> ListFileNames(string directory);
    void DownloadFile(string remotePath, Stream output);
    bool Exists(string remotePath);
    void CreateDirectory(string remotePath);
    void RenameFile(string sourcePath, string targetPath);
}

/// <summary>SSH.NET-backed <see cref="ISftpFileSystem"/>.</summary>
public sealed class SftpClientAdapter : ISftpFileSystem, IDisposable
{
    private readonly SftpClient _client;

    public SftpClientAdapter(SftpClient client) => _client = client;

    public void Connect() => _client.Connect();

    public IReadOnlyList<string> ListFileNames(string directory)
        => _client.ListDirectory(directory)
            .Where(e => !e.IsDirectory && e.Name is not ("." or ".."))
            .Select(e => e.Name)
            .ToList();

    public void DownloadFile(string remotePath, Stream output)
        => _client.DownloadFile(remotePath, output);

    public bool Exists(string remotePath) => _client.Exists(remotePath);
    public void CreateDirectory(string remotePath) => _client.CreateDirectory(remotePath);
    public void RenameFile(string sourcePath, string targetPath) => _client.RenameFile(sourcePath, targetPath);
    public void Dispose() => _client.Dispose();
}

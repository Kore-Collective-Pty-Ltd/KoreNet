using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace UniversalBridges.Module.Services;

/// <summary>Validates catalogue completeness and endpoint transport reachability without asserting chain identity.</summary>
public sealed class MainnetCatalogMonitorService : BackgroundService
{
    private static readonly TimeSpan Interval = TimeSpan.FromMinutes(5);
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly MainnetCatalogState _state;
    private readonly ILogger<MainnetCatalogMonitorService> _logger;

    public MainnetCatalogMonitorService(
        IHttpClientFactory httpClientFactory,
        MainnetCatalogState state,
        ILogger<MainnetCatalogMonitorService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _state = state;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            await CheckAsync(stoppingToken);
            await Task.Delay(Interval, stoppingToken);
        }
    }

    private async Task CheckAsync(CancellationToken cancellationToken)
    {
        var path = Environment.GetEnvironmentVariable("MAINNET_CATALOG_PATH");
        if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
        {
            _state.Update(0, 0, 1);
            _logger.LogError("Mainnet catalogue is unavailable at {Path}", path);
            return;
        }

        MainnetCatalog? catalog;
        try
        {
            var deserializer = new DeserializerBuilder()
                .WithNamingConvention(UnderscoredNamingConvention.Instance)
                .IgnoreUnmatchedProperties()
                .Build();
            catalog = deserializer.Deserialize<MainnetCatalog>(await File.ReadAllTextAsync(path, cancellationToken));
        }
        catch (Exception ex)
        {
            _state.Update(0, 0, 1);
            _logger.LogError(ex, "Mainnet catalogue could not be parsed");
            return;
        }

        var entries = catalog?.Mainnets ?? [];
        var blocked = entries.Count(entry =>
            string.IsNullOrWhiteSpace(entry.RpcUrl)
            || entry.RpcUrl.Contains("example.com", StringComparison.OrdinalIgnoreCase));
        var candidates = entries.Where(entry => !string.IsNullOrWhiteSpace(entry.RpcUrl)
            && !entry.RpcUrl.Contains("example.com", StringComparison.OrdinalIgnoreCase)).ToList();
        var reachable = 0;
        using var semaphore = new SemaphoreSlim(12);
        var client = _httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(8);
        var tasks = candidates.Select(async entry =>
        {
            await semaphore.WaitAsync(cancellationToken);
            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, entry.RpcUrl);
                using var response = await client.SendAsync(
                    request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
                if ((int)response.StatusCode < 500)
                {
                    Interlocked.Increment(ref reachable);
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogWarning("Mainnet transport unavailable for {Mainnet}: {Message}", entry.Name, ex.Message);
            }
            finally
            {
                semaphore.Release();
            }
        });
        await Task.WhenAll(tasks);
        _state.Update(entries.Count, reachable, blocked);
        _logger.LogInformation(
            "Mainnet catalogue transport check: {Reachable}/{Declared} reachable, {Blocked} blocked. Chain identity requires adapter validation.",
            reachable, entries.Count, blocked);
    }

    private sealed class MainnetCatalog
    {
        public List<MainnetEntry> Mainnets { get; init; } = [];
    }

    private sealed class MainnetEntry
    {
        public string Name { get; init; } = string.Empty;
        public string? RpcUrl { get; init; }
    }
}

public sealed class MainnetCatalogState
{
    public int Declared { get; private set; }
    public int Reachable { get; private set; }
    public int Blocked { get; private set; }
    public DateTimeOffset? CheckedAt { get; private set; }

    public void Update(int declared, int reachable, int blocked)
    {
        Declared = declared;
        Reachable = reachable;
        Blocked = blocked;
        CheckedAt = DateTimeOffset.UtcNow;
    }

    public bool IsCurrent(TimeSpan maximumAge) =>
        Declared > 0
        && Blocked == 0
        && Reachable == Declared
        && CheckedAt >= DateTimeOffset.UtcNow - maximumAge;
}

using System.Diagnostics;
using Microsoft.Extensions.Options;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed class IntegrationDependencyOptions
{
    public Dictionary<string, IntegrationDependency> Payments { get; init; } = Required(
        "stripe", "wise", "okx", "binance", "coinbase", "vale", "kraken",
        "ovex", "vertofx", "korepay", "korepayx");
    public Dictionary<string, IntegrationDependency> Dlt { get; init; } = Required(
        "ull", "ubl", "ual", "uv", "koreledger", "korechain");
    public Dictionary<string, IntegrationDependency> Orchestration { get; init; } = Required(
        "koremesh", "koreorchestrator", "sentinel");

    private static Dictionary<string, IntegrationDependency> Required(params string[] names) =>
        names.ToDictionary(
            name => name,
            _ => new IntegrationDependency { Required = true },
            StringComparer.OrdinalIgnoreCase);
}

public sealed class IntegrationDependency
{
    public string? Endpoint { get; init; }
    public string HealthPath { get; init; } = "/health";
    public bool Required { get; init; } = true;
}

public sealed record DependencyEvidence(
    string Name,
    bool Required,
    string Status,
    int? HttpStatus,
    long LatencyMs,
    string? Endpoint,
    string? Error);

public sealed record IntegrationDiagnostic(
    string Category,
    string Status,
    bool Ready,
    IReadOnlyList<DependencyEvidence> Dependencies,
    FabricWorkspaceSnapshot? Fabric,
    DateTime TimestampUtc);

public interface IIntegrationDiagnosticsService
{
    Task<IntegrationDiagnostic> DiagnoseAsync(string category, CancellationToken cancellationToken = default);
}

public sealed class IntegrationDiagnosticsService : IIntegrationDiagnosticsService
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IMicrosoftFabricIntegrationService _fabricService;
    private readonly IntegrationDependencyOptions _options;

    public IntegrationDiagnosticsService(
        IHttpClientFactory httpClientFactory,
        IMicrosoftFabricIntegrationService fabricService,
        IOptions<IntegrationDependencyOptions> options)
    {
        _httpClientFactory = httpClientFactory;
        _fabricService = fabricService;
        _options = options.Value;
    }

    public async Task<IntegrationDiagnostic> DiagnoseAsync(
        string category,
        CancellationToken cancellationToken = default)
    {
        var dependencies = category.ToLowerInvariant() switch
        {
            "payments" => _options.Payments,
            "dlt" => _options.Dlt,
            "orchestration" => _options.Orchestration,
            "omniversal" => MergeAll(),
            "quantum" => _options.Orchestration,
            "grandmaster" => _options.Orchestration,
            _ => throw new ArgumentException("Unknown diagnostics category", nameof(category))
        };

        FabricWorkspaceSnapshot? fabric = null;
        string? fabricError = null;
        try
        {
            fabric = await _fabricService.GetWorkspaceSnapshotAsync(cancellationToken);
        }
        catch (Exception error)
        {
            fabricError = error.Message;
        }

        var evidence = await Task.WhenAll(dependencies.Select(pair =>
            ProbeAsync(pair.Key, pair.Value, cancellationToken)));
        var fabricReady = fabric is not null;
        var dependenciesReady = evidence.All(item => !item.Required || item.Status == "AVAILABLE");
        var ready = fabricReady && dependenciesReady;
        if (!fabricReady)
        {
            evidence = [.. evidence, new DependencyEvidence(
                "microsoft-fabric", true, "UNAVAILABLE", null, 0,
                "https://api.fabric.microsoft.com", fabricError)];
        }

        return new IntegrationDiagnostic(
            category,
            ready ? "READY" : "NOT_READY",
            ready,
            evidence,
            fabric,
            DateTime.UtcNow);
    }

    private Dictionary<string, IntegrationDependency> MergeAll()
    {
        var merged = new Dictionary<string, IntegrationDependency>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in _options.Payments.Concat(_options.Dlt).Concat(_options.Orchestration))
        {
            merged[item.Key] = item.Value;
        }
        return merged;
    }

    private async Task<DependencyEvidence> ProbeAsync(
        string name,
        IntegrationDependency dependency,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(dependency.Endpoint))
        {
            return new DependencyEvidence(name, dependency.Required, "MISSING", null, 0, null, "Endpoint is not configured");
        }
        if (!Uri.TryCreate(dependency.Endpoint, UriKind.Absolute, out var endpoint)
            || (!string.Equals(endpoint.Scheme, Uri.UriSchemeHttp, StringComparison.OrdinalIgnoreCase)
                && !string.Equals(endpoint.Scheme, Uri.UriSchemeHttps, StringComparison.OrdinalIgnoreCase)))
        {
            return new DependencyEvidence(name, dependency.Required, "INVALID", null, 0, dependency.Endpoint, "Endpoint is invalid");
        }

        var stopwatch = Stopwatch.StartNew();
        try
        {
            var requestUri = new Uri(endpoint, dependency.HealthPath.TrimStart('/'));
            using var response = await _httpClientFactory.CreateClient("IntegrationDiagnostics")
                .GetAsync(requestUri, cancellationToken);
            stopwatch.Stop();
            return new DependencyEvidence(
                name,
                dependency.Required,
                response.IsSuccessStatusCode ? "AVAILABLE" : "DEGRADED",
                (int)response.StatusCode,
                stopwatch.ElapsedMilliseconds,
                endpoint.GetLeftPart(UriPartial.Authority),
                response.IsSuccessStatusCode ? null : $"HTTP {(int)response.StatusCode}");
        }
        catch (Exception error) when (error is HttpRequestException or TaskCanceledException)
        {
            stopwatch.Stop();
            return new DependencyEvidence(
                name, dependency.Required, "UNAVAILABLE", null,
                stopwatch.ElapsedMilliseconds, endpoint.GetLeftPart(UriPartial.Authority), error.Message);
        }
    }
}

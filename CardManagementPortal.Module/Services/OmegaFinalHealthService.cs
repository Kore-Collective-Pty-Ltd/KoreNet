namespace CardManagementPortal.Module.Services;

public interface IOmegaFinalHealthService
{
    Task<OmegaFinalHealthSnapshot> GetAsync(string surface, CancellationToken cancellationToken = default);
}

public sealed class OmegaFinalHealthService : IOmegaFinalHealthService
{
    private sealed record Dependency(string Name, string ClientName, string Path);

    private static readonly IReadOnlyDictionary<string, Dependency[]> Surfaces =
        new Dictionary<string, Dependency[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["omniversal"] =
            [
                new("KMA", "KMAAPI", "/health"),
                new("UV", "UVAPI", "/health"),
                new("KoreOrchestrator", "KoreOrchestratorAPI", "/health"),
                new("KoreCardGateway", "KoreCardGatewayAPI", "/health"),
                new("KoreAudit", "KoreAuditAPI", "/health")
            ],
            ["quantum"] =
            [
                new("QuantumHandshake", "QuantumAPI", "/health")
            ],
            ["grandmaster"] =
            [
                new("KoreOrchestrator", "KoreOrchestratorAPI", "/health"),
                new("Quest", "QuestAPI", "/health"),
                new("OneKore", "OneKoreAPI", "/health")
            ],
            ["dlt"] =
            [
                new("ULL", "ULLAPI", "/health"),
                new("UAL", "UALAPI", "/health"),
                new("KoreLedger", "KoreLedgerAPI", "/health"),
                new("KoreChain", "BlockchainAPI", "/health")
            ],
            ["payments"] =
            [
                new("KorePay", "KorePayAPI", "/health"),
                new("Settlement", "SettlementAPI", "/health"),
                new("SwiftBridge", "SwiftBridgeAPI", "/health"),
                new("KoreCardGateway", "KoreCardGatewayAPI", "/health")
            ]
        };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<OmegaFinalHealthService> _logger;

    public OmegaFinalHealthService(
        IHttpClientFactory httpClientFactory,
        ILogger<OmegaFinalHealthService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
    }

    public async Task<OmegaFinalHealthSnapshot> GetAsync(
        string surface,
        CancellationToken cancellationToken = default)
    {
        if (!Surfaces.TryGetValue(surface, out var dependencies))
        {
            throw new ArgumentOutOfRangeException(nameof(surface), surface, "Unknown OmegaFinal health surface.");
        }

        var correlationId = Guid.NewGuid().ToString();
        var checks = await Task.WhenAll(dependencies.Select(dependency =>
            ProbeAsync(dependency, correlationId, cancellationToken)));
        var verified = checks.All(check => check.Available);
        return new OmegaFinalHealthSnapshot(
            Surface: surface,
            Status: verified ? "verified" : "degraded",
            Verified: verified,
            CorrelationId: correlationId,
            TimestampUtc: DateTimeOffset.UtcNow,
            Dependencies: checks);
    }

    private async Task<OmegaFinalDependencyStatus> ProbeAsync(
        Dependency dependency,
        string correlationId,
        CancellationToken cancellationToken)
    {
        try
        {
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(TimeSpan.FromSeconds(2));
            using var response = await _httpClientFactory
                .CreateClient(dependency.ClientName)
                .GetAsync(dependency.Path, timeout.Token);
            var available = response.IsSuccessStatusCode;
            return new OmegaFinalDependencyStatus(
                dependency.Name,
                available,
                (int)response.StatusCode,
                available ? null : response.ReasonPhrase);
        }
        catch (Exception exception) when (exception is HttpRequestException or TaskCanceledException)
        {
            _logger.LogWarning(
                exception,
                "OmegaFinal dependency probe failed. CorrelationId={CorrelationId} Surface={Surface}",
                correlationId,
                dependency.Name);
            return new OmegaFinalDependencyStatus(
                dependency.Name,
                false,
                null,
                exception.GetType().Name);
        }
    }
}

public sealed record OmegaFinalHealthSnapshot(
    string Surface,
    string Status,
    bool Verified,
    string CorrelationId,
    DateTimeOffset TimestampUtc,
    IReadOnlyList<OmegaFinalDependencyStatus> Dependencies);

public sealed record OmegaFinalDependencyStatus(
    string Name,
    bool Available,
    int? StatusCode,
    string? Error);
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Genesys.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Genesys.Module.Services;

public interface IGenesysChannelRouter
{
    Task<GenesysRouteResult> RouteAsync(GenesysRouteRequest request, CancellationToken ct = default);
}

public interface IGenesysOrchestrationService
{
    Task<GenesysOrchestrationResult> OrchestrateAsync(GenesysOrchestrationRequest request, CancellationToken ct = default);
    GenesysHealthResult GetHealth();
}

public sealed class GenesysChannelRouter : IGenesysChannelRouter
{
    private static readonly Dictionary<string, (string Module, string Endpoint)> ChannelRoutes = new(StringComparer.OrdinalIgnoreCase)
    {
        ["VOICE"] = ("KoreOps", "/api/v1/pnr/go-live/status"),
        ["CHAT"] = ("LAURA", "/laura/workflow/execute"),
        ["EMAIL"] = ("LAURA", "/laura/notification"),
        ["SMS"] = ("LAURA", "/laura/notification"),
        ["SETTLEMENT"] = ("SATOSHI", "/api/v1/settlement/execute"),
        ["BANKING"] = ("Banking", "/api/v1/banking/accounts"),
        ["KOREID"] = ("KoreID", "/api/koreid/authenticate"),
        ["LIFE"] = ("LIFE", "/life/route"),
    };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<GenesysChannelRouter> _logger;

    public GenesysChannelRouter(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<GenesysChannelRouter> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<GenesysRouteResult> RouteAsync(GenesysRouteRequest request, CancellationToken ct = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString("N")
            : request.CorrelationId;

        if (!ChannelRoutes.TryGetValue(request.Channel, out var route))
            return new GenesysRouteResult
            {
                Success = false,
                CorrelationId = correlationId,
                Error = $"Unknown Genesys channel '{request.Channel}'"
            };

        var baseUrl = ResolveModuleBaseUrl(route.Module);
        var client = _httpClientFactory.CreateClient("GenesysRouter");
        client.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");

        var body = JsonSerializer.Serialize(new
        {
            correlationId,
            request.Channel,
            request.Intent,
            request.KoreId,
            request.Payload,
            timestamp = DateTimeOffset.UtcNow,
        });

        using var content = new StringContent(body, Encoding.UTF8, "application/json");
        var response = await client.PostAsync(route.Endpoint.TrimStart('/'), content, ct);
        var responseBody = await response.Content.ReadAsStringAsync(ct);

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogWarning(
                "genesys.route.failed channel={Channel} module={Module} status={Status}",
                request.Channel, route.Module, (int)response.StatusCode);
            return new GenesysRouteResult
            {
                Success = false,
                CorrelationId = correlationId,
                TargetModule = route.Module,
                TargetEndpoint = route.Endpoint,
                ResponseBody = responseBody,
                Error = $"HTTP {(int)response.StatusCode}"
            };
        }

        _logger.LogInformation(
            "genesys.route.ok channel={Channel} module={Module} correlationId={CorrelationId}",
            request.Channel, route.Module, correlationId);

        return new GenesysRouteResult
        {
            Success = true,
            CorrelationId = correlationId,
            TargetModule = route.Module,
            TargetEndpoint = route.Endpoint,
            ResponseBody = responseBody,
        };
    }

    private string ResolveModuleBaseUrl(string module) =>
        _configuration[$"Genesys:ModuleEndpoints:{module}"]
        ?? _configuration[$"EcosystemServices:{module}:Url"]
        ?? $"http://{module.ToLowerInvariant()}.korenet.svc:80";
}

public sealed class GenesysOrchestrationService : IGenesysOrchestrationService
{
    private readonly IGenesysChannelRouter _router;
    private readonly ILogger<GenesysOrchestrationService> _logger;

    public GenesysOrchestrationService(
        IGenesysChannelRouter router,
        ILogger<GenesysOrchestrationService> logger)
    {
        _router = router;
        _logger = logger;
    }

    public async Task<GenesysOrchestrationResult> OrchestrateAsync(
        GenesysOrchestrationRequest request,
        CancellationToken ct = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString("N")
            : request.CorrelationId;

        var stepResults = new List<GenesysStepResult>();
        foreach (var step in request.Steps)
        {
            var channel = step.Contains(':') ? step.Split(':')[0] : step;
            var routeResult = await _router.RouteAsync(new GenesysRouteRequest
            {
                CorrelationId = correlationId,
                Channel = channel,
                Intent = request.WorkflowId,
                Payload = request.Payload,
            }, ct);

            stepResults.Add(new GenesysStepResult
            {
                Step = step,
                Status = routeResult.Success ? "OK" : "ERROR",
                Detail = routeResult.Success
                    ? routeResult.ResponseBody
                    : routeResult.Error ?? "route failed",
            });

            if (!routeResult.Success)
            {
                return new GenesysOrchestrationResult
                {
                    Success = false,
                    CorrelationId = correlationId,
                    Steps = stepResults,
                    Error = routeResult.Error,
                };
            }
        }

        _logger.LogInformation(
            "genesys.orchestration.complete correlationId={CorrelationId} steps={Steps}",
            correlationId, stepResults.Count);

        return new GenesysOrchestrationResult
        {
            Success = true,
            CorrelationId = correlationId,
            Steps = stepResults,
        };
    }

    public GenesysHealthResult GetHealth() => new()
    {
        IntegratedModules = new[]
        {
            "KoreOps", "LAURA", "SATOSHI", "Banking", "KoreID", "LIFE", "KORS", "KoreNation"
        }
    };
}

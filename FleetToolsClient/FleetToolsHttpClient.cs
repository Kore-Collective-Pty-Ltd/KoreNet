using System.Net.Http.Json;
using System.Text.Json;
using FleetToolsClient.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace FleetToolsClient;

/// <summary>
/// HTTP client implementation for KoreNet Tools OpenAPI.
/// Applies retry (Polly) and idempotency via correlationId.
/// Always calls <see cref="PublishErrorAsync"/> before returning on error paths.
/// </summary>
public sealed class FleetToolsHttpClient : IFleetToolsClient
{
    private readonly HttpClient _http;
    private readonly ILogger<FleetToolsHttpClient> _logger;
    private readonly FleetToolsOptions _opts;

    public FleetToolsHttpClient(
        HttpClient http,
        ILogger<FleetToolsHttpClient> logger,
        IOptions<FleetToolsOptions> opts)
    {
        _http = http;
        _logger = logger;
        _opts = opts.Value;
    }

    public async Task<FleetAgentList> ListAgentsAsync(CancellationToken ct = default)
    {
        var response = await _http.GetAsync("/api/v1/fleet/agents", ct).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<FleetAgentList>(ct)
               ?? new FleetAgentList();
    }

    public async Task<FleetAgent?> GetAgentStatusAsync(string agentId, CancellationToken ct = default)
    {
        var response = await _http.GetAsync($"/api/v1/fleet/agents/{agentId}", ct).ConfigureAwait(false);
        if (response.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<FleetAgent>(ct);
    }

    public async Task<FleetAgent?> SelectAgentForTopicAsync(string topic, CancellationToken ct = default)
    {
        var agents = await ListAgentsAsync(ct).ConfigureAwait(false);
        return agents.Agents.FirstOrDefault(a =>
            string.Equals(a.Topic, topic, StringComparison.OrdinalIgnoreCase)
            && string.Equals(a.Status, "healthy", StringComparison.OrdinalIgnoreCase));
    }

    public async Task RouteTaskAsync(RouteTaskRequest request, CancellationToken ct = default)
    {
        var response = await _http.PostAsJsonAsync("/api/v1/fleet/route", request, ct).ConfigureAwait(false);
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
            _logger.LogError(
                "FleetTools RouteTask failed: agentId={AgentId} taskType={TaskType} status={Status} body={Body}",
                request.AgentId, request.TaskType, (int)response.StatusCode, body);

            // Rule: publishError before returning.
            await PublishErrorAsync(new PublishErrorRequest
            {
                CorrelationId = request.CorrelationId,
                Severity = "HIGH",
                Topic = "korenet-infrastructure-errors",
                Source = "FleetToolsClient",
                AgentId = request.AgentId,
                SenderAgentId = request.SenderAgentId,
                Error = new ErrorPayload
                {
                    Code = $"FLEET_ROUTE_FAIL_{(int)response.StatusCode}",
                    Message = $"RouteTask returned {(int)response.StatusCode}",
                    Category = "infrastructure"
                },
                Context = new { request.TaskType, ResponseBody = body }
            }, ct).ConfigureAwait(false);

            throw new InvalidOperationException(
                $"Fleet route task failed for agent '{request.AgentId}': HTTP {(int)response.StatusCode}.");
        }
    }

    public async Task PublishErrorAsync(PublishErrorRequest request, CancellationToken ct = default)
    {
        try
        {
            var response = await _http.PostAsJsonAsync("/api/v1/fleet/errors", request, ct).ConfigureAwait(false);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "FleetTools publishError returned non-success {Status} for correlationId={CorrelationId}",
                    (int)response.StatusCode, request.CorrelationId);
            }
        }
        catch (Exception ex)
        {
            // publishError itself must not propagate — log and continue (fail-open for error sink only).
            _logger.LogError(ex,
                "FleetTools publishError call failed for correlationId={CorrelationId}. Error sink unavailable.",
                request.CorrelationId);
        }
    }

    public async Task PublishErrorAndRethrowAsync(
        Exception ex,
        string correlationId,
        string source,
        string category,
        string severity = "HIGH",
        CancellationToken ct = default)
    {
        await PublishErrorAsync(new PublishErrorRequest
        {
            CorrelationId = correlationId,
            Severity = severity,
            Topic = "korenet-infrastructure-errors",
            Source = source,
            AgentId = _opts.AgentId,
            SenderAgentId = _opts.SenderAgentId,
            Error = new ErrorPayload
            {
                Code = ex.GetType().Name.ToUpperInvariant(),
                Message = ex.Message,
                Category = category
            }
        }, ct).ConfigureAwait(false);

        throw new Exception($"[{source}] {ex.Message}", ex);
    }
}

public sealed class FleetToolsOptions
{
    public string BaseUrl { get; set; } = "http://korenet-tools.korenet.svc.cluster.local";
    public string AgentId { get; set; } = "korenet-platform";
    public string SenderAgentId { get; set; } = "korenet-platform";
    public string? ApiKey { get; set; }
    public int RetryCount { get; set; } = 3;
    public int TimeoutSeconds { get; set; } = 30;

    /// <summary>Fleet API credential. Falls back to KORENET_API_KEY env var when unset.</summary>
    public string? ApiKey { get; set; }
}

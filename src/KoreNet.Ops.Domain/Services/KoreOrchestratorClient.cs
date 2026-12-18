namespace KoreNet.Ops.Domain.Services;

using System.Net.Http.Json;
using System.Text.Json;
using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Exceptions;
using KoreNet.Ops.Domain.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class KoreOrchestratorClient : IKoreOrchestratorClient
{
    private readonly HttpClient _httpClient;
    private readonly OrchestratorOptions _options;
    private readonly ILogger<KoreOrchestratorClient> _logger;
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    public KoreOrchestratorClient(
        HttpClient httpClient,
        IOptions<OrchestratorOptions> options,
        ILogger<KoreOrchestratorClient> logger)
    {
        _httpClient = httpClient;
        _options = options.Value;
        _logger = logger;

        _httpClient.BaseAddress = new Uri(_options.ApiBaseUrl);
        _httpClient.Timeout = TimeSpan.FromSeconds(_options.TimeoutSeconds);
    }

    public async Task<WorkflowHandle> CreateWorkflowAsync(string workflowName, string correlationId, CancellationToken ct = default)
    {
        await EnsureHealthyAsync(ct);

        var request = new { workflowName, correlationId };
        var response = await _httpClient.PostAsJsonAsync("/api/v1/workflows", request, JsonOptions, ct);
        response.EnsureSuccessStatusCode();

        var handle = await response.Content.ReadFromJsonAsync<WorkflowHandle>(JsonOptions, ct);
        if (handle is null)
        {
            throw new InvalidOperationException("Orchestrator returned null workflow handle.");
        }

        _logger.LogInformation("Created workflow {WorkflowId} for {WorkflowName}", handle.WorkflowId, workflowName);
        return handle;
    }

    public async Task<StepToken> RequestStepTokenAsync(string workflowId, string stepName, CancellationToken ct = default)
    {
        await EnsureHealthyAsync(ct);

        var request = new { workflowId, stepName };
        var response = await _httpClient.PostAsJsonAsync($"/api/v1/workflows/{workflowId}/steps/{stepName}/token", request, JsonOptions, ct);
        response.EnsureSuccessStatusCode();

        var token = await response.Content.ReadFromJsonAsync<StepToken>(JsonOptions, ct);
        if (token is null)
        {
            throw new InvalidOperationException("Orchestrator returned null step token.");
        }

        _logger.LogInformation("Acquired step token for workflow {WorkflowId} step {StepName}", workflowId, stepName);
        return token;
    }

    public async Task ReportStepResultAsync(string workflowId, string stepName, StepResult result, CancellationToken ct = default)
    {
        var response = await _httpClient.PostAsJsonAsync(
            $"/api/v1/workflows/{workflowId}/steps/{stepName}/result", result, JsonOptions, ct);
        response.EnsureSuccessStatusCode();

        _logger.LogInformation("Reported step result for workflow {WorkflowId} step {StepName}: success={Success}",
            workflowId, stepName, result.Success);
    }

    public async Task ReportStateAsync(string workflowId, string state, string? detail = null, CancellationToken ct = default)
    {
        var payload = new { workflowId, state, detail };
        var response = await _httpClient.PostAsJsonAsync($"/api/v1/workflows/{workflowId}/state", payload, JsonOptions, ct);
        response.EnsureSuccessStatusCode();

        _logger.LogInformation("Reported state {State} for workflow {WorkflowId}", state, workflowId);
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            var response = await _httpClient.GetAsync("/health", ct);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _logger.LogWarning(ex, "Orchestrator health check failed at {BaseUrl}", _options.ApiBaseUrl);
            return false;
        }
    }

    private async Task EnsureHealthyAsync(CancellationToken ct)
    {
        if (!_options.Enabled)
        {
            return;
        }

        bool healthy = await HealthCheckAsync(ct);
        if (!healthy)
        {
            throw new OrchestratorUnreachableException(_options.ApiBaseUrl);
        }
    }
}

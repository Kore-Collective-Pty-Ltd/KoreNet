using System.Net.Http.Json;
using System.Text.Json.Nodes;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Core.Interfaces;
using KoreNet.Workspace.Infrastructure.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Workspace.Infrastructure.Services;

public sealed class WorkspaceLiveGateway : IWorkspaceLiveGateway
{
    private readonly HttpClient _httpClient;
    private readonly WorkspaceLiveDependencyOptions _options;
    private readonly ILogger<WorkspaceLiveGateway> _logger;

    public WorkspaceLiveGateway(
        HttpClient httpClient,
        IOptions<WorkspaceLiveDependencyOptions> options,
        ILogger<WorkspaceLiveGateway> logger)
    {
        _httpClient = httpClient;
        _options = options.Value;
        _logger = logger;
    }

    public Task<JsonNode> GetDashboardAsync(string correlationId, CancellationToken ct = default)
        => SendAsync(HttpMethod.Get, _options.DashboardEndpoint!, null, correlationId, ct);

    public Task<JsonNode> ExecuteWorkflowAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => SendAsync(HttpMethod.Post, _options.WorkflowEndpoint!, payload, correlationId, ct);

    public Task<JsonNode> RecordAccountingAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => SendAsync(HttpMethod.Post, _options.AccountingEndpoint!, payload, correlationId, ct);

    public Task<JsonNode> SubmitSignatureAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => SendAsync(HttpMethod.Post, _options.SignatureEndpoint!, payload, correlationId, ct);

    private async Task<JsonNode> SendAsync(HttpMethod method, string endpoint, JsonNode? payload, string correlationId, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(method, endpoint);
        request.Headers.TryAddWithoutValidation("x-correlation-id", correlationId);

        if (payload is not null)
        {
            request.Content = JsonContent.Create(payload);
        }

        HttpResponseMessage response;
        try
        {
            response = await _httpClient.SendAsync(request, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Workspace live dependency call failed. correlationId={CorrelationId}, endpoint={Endpoint}",
                correlationId,
                endpoint);

            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.UpstreamCallFailed,
                $"Failed calling live dependency endpoint: {endpoint}",
                correlationId,
                503,
                "HIGH",
                ex);
        }

        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            _logger.LogError(
                "Workspace live dependency returned non-success status. correlationId={CorrelationId}, endpoint={Endpoint}, statusCode={StatusCode}, body={Body}",
                correlationId,
                endpoint,
                (int)response.StatusCode,
                body);

            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.UpstreamCallFailed,
                $"Live dependency returned status {(int)response.StatusCode} for endpoint: {endpoint}",
                correlationId,
                503,
                "HIGH");
        }

        try
        {
            var node = await response.Content.ReadFromJsonAsync<JsonNode>(cancellationToken: ct);
            if (node is null)
            {
                throw new InvalidOperationException("Upstream returned empty payload.");
            }

            return node;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Workspace live dependency returned invalid JSON payload. correlationId={CorrelationId}, endpoint={Endpoint}",
                correlationId,
                endpoint);

            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.UpstreamPayloadInvalid,
                $"Invalid payload from live dependency endpoint: {endpoint}",
                correlationId,
                503,
                "HIGH",
                ex);
        }
    }
}

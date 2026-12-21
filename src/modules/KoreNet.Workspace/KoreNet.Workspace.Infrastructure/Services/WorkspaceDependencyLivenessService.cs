using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Core.Interfaces;
using KoreNet.Workspace.Infrastructure.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Workspace.Infrastructure.Services;

public sealed class WorkspaceDependencyLivenessService : IWorkspaceDependencyLivenessService
{
    private readonly HttpClient _httpClient;
    private readonly WorkspaceLiveDependencyOptions _options;
    private readonly ILogger<WorkspaceDependencyLivenessService> _logger;

    public WorkspaceDependencyLivenessService(
        HttpClient httpClient,
        IOptions<WorkspaceLiveDependencyOptions> options,
        ILogger<WorkspaceDependencyLivenessService> logger)
    {
        _httpClient = httpClient;
        _options = options.Value;
        _logger = logger;
    }

    public async Task EnsureDependenciesReachableAsync(string correlationId, CancellationToken ct = default)
    {
        var checks = new (string Name, string Endpoint)[]
        {
            ("dashboard", _options.DashboardEndpoint!),
            ("workflow", _options.WorkflowEndpoint!),
            ("accounting", _options.AccountingEndpoint!),
            ("signature", _options.SignatureEndpoint!),
            ("audit", _options.AuditEndpoint!),
        };

        var failed = new List<string>();

        foreach (var check in checks)
        {
            using var request = new HttpRequestMessage(HttpMethod.Options, check.Endpoint);
            request.Headers.TryAddWithoutValidation("x-correlation-id", correlationId);

            try
            {
                using var response = await _httpClient.SendAsync(request, ct);
                if ((int)response.StatusCode >= 500)
                {
                    failed.Add($"{check.Name}:{(int)response.StatusCode}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Workspace dependency probe failed. dependency={Dependency}, correlationId={CorrelationId}",
                    check.Name,
                    correlationId);

                failed.Add($"{check.Name}:exception");
            }
        }

        if (failed.Count > 0)
        {
            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.DependencyProbeFailed,
                $"Workspace dependency liveness probe failed: {string.Join(",", failed)}",
                correlationId,
                503,
                "HIGH");
        }
    }
}
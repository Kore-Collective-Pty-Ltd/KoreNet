using System.Net.Http.Json;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Infrastructure.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Workspace.Infrastructure.Services;

public sealed class WorkspaceFailGateAuditPublisher : IWorkspaceFailGateAuditPublisher
{
    private readonly HttpClient _httpClient;
    private readonly WorkspaceLiveDependencyOptions _options;
    private readonly ILogger<WorkspaceFailGateAuditPublisher> _logger;

    public WorkspaceFailGateAuditPublisher(
        HttpClient httpClient,
        IOptions<WorkspaceLiveDependencyOptions> options,
        ILogger<WorkspaceFailGateAuditPublisher> logger)
    {
        _httpClient = httpClient;
        _options = options.Value;
        _logger = logger;
    }

    public async Task PublishAsync(WorkspaceFailGateAuditEvent auditEvent, CancellationToken ct = default)
    {
        HttpResponseMessage response;
        try
        {
            response = await _httpClient.PostAsJsonAsync(_options.AuditEndpoint!, auditEvent, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Workspace audit publish failed before response. correlationId={CorrelationId}, code={Code}",
                auditEvent.CorrelationId,
                auditEvent.Code);

            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.AuditPublishFailed,
                "Failed to publish workspace failgate audit event.",
                auditEvent.CorrelationId,
                503,
                "CRITICAL",
                ex);
        }

        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            _logger.LogError(
                "Workspace audit publish returned non-success. correlationId={CorrelationId}, code={Code}, statusCode={StatusCode}, body={Body}",
                auditEvent.CorrelationId,
                auditEvent.Code,
                (int)response.StatusCode,
                body);

            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.AuditPublishFailed,
                $"Audit endpoint returned status {(int)response.StatusCode}.",
                auditEvent.CorrelationId,
                503,
                "CRITICAL");
        }
    }
}

using KoreNet.Workspace.Core.FailGate;

namespace KoreNet.Workspace.Host.Services;

public sealed class WorkspaceStartupFailGateHostedService : IHostedService
{
    private readonly IWorkspaceFailGateAuditPublisher _auditPublisher;
    private readonly ILogger<WorkspaceStartupFailGateHostedService> _logger;

    public WorkspaceStartupFailGateHostedService(
        IWorkspaceFailGateAuditPublisher auditPublisher,
        ILogger<WorkspaceStartupFailGateHostedService> logger)
    {
        _auditPublisher = auditPublisher;
        _logger = logger;
    }

    public async Task StartAsync(CancellationToken cancellationToken)
    {
        var correlationId = $"workspace-startup-{Guid.CreateVersion7():N}";

        try
        {
            WorkspaceFailGateCatalog.ValidateOrThrow(correlationId);
        }
        catch (WorkspaceFailGateException fg)
        {
            _logger.LogCritical(
                "Workspace startup failgate rejection. code={Code}, correlationId={CorrelationId}, message={Message}",
                fg.Code,
                fg.CorrelationId,
                fg.Message);

            await _auditPublisher.PublishAsync(
                new WorkspaceFailGateAuditEvent(
                    fg.CorrelationId,
                    fg.Code,
                    fg.Severity,
                    "KoreNet.Workspace.Host.Startup",
                    fg.Message,
                    DateTime.UtcNow,
                    new Dictionary<string, string>
                    {
                        ["phase"] = "startup",
                        ["service"] = nameof(WorkspaceStartupFailGateHostedService)
                    }),
                cancellationToken);

            throw;
        }
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
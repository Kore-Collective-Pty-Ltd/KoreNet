using System.Text.Json.Nodes;
using KoreNet.Workspace.Core.Interfaces;

namespace KoreNet.Workspace.Application.Services;

public sealed class WorkspaceDashboardService : IWorkspaceDashboardService
{
    private readonly IWorkspaceLiveGateway _liveGateway;

    public WorkspaceDashboardService(IWorkspaceLiveGateway liveGateway)
    {
        _liveGateway = liveGateway;
    }

    public Task<JsonNode> GetDashboardAsync(string correlationId, CancellationToken ct = default)
        => _liveGateway.GetDashboardAsync(correlationId, ct);
}

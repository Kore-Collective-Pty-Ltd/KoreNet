using System.Text.Json.Nodes;
using KoreNet.Workspace.Core.Interfaces;

namespace KoreNet.Workspace.Application.Services;

public sealed class WorkflowService : IWorkflowService
{
    private readonly IWorkspaceLiveGateway _liveGateway;

    public WorkflowService(IWorkspaceLiveGateway liveGateway)
    {
        _liveGateway = liveGateway;
    }

    public Task<JsonNode> ExecuteAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => _liveGateway.ExecuteWorkflowAsync(payload, correlationId, ct);
}

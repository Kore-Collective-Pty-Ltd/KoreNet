using System.Text.Json.Nodes;
using KoreNet.Workspace.Core.Interfaces;

namespace KoreNet.Workspace.Application.Services;

public sealed class AccountingService : IAccountingService
{
    private readonly IWorkspaceLiveGateway _liveGateway;

    public AccountingService(IWorkspaceLiveGateway liveGateway)
    {
        _liveGateway = liveGateway;
    }

    public Task<JsonNode> RecordAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => _liveGateway.RecordAccountingAsync(payload, correlationId, ct);
}

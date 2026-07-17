using System.Text.Json.Nodes;
using KoreNet.Workspace.Core.Interfaces;

namespace KoreNet.Workspace.Application.Services;

public sealed class SignatureService : ISignatureService
{
    private readonly IWorkspaceLiveGateway _liveGateway;

    public SignatureService(IWorkspaceLiveGateway liveGateway)
    {
        _liveGateway = liveGateway;
    }

    public Task<JsonNode> SubmitAsync(JsonNode payload, string correlationId, CancellationToken ct = default)
        => _liveGateway.SubmitSignatureAsync(payload, correlationId, ct);
}

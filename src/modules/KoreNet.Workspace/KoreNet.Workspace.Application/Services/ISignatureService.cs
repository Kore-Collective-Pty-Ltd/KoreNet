using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Application.Services;

public interface ISignatureService
{
    Task<JsonNode> SubmitAsync(JsonNode payload, string correlationId, CancellationToken ct = default);
}

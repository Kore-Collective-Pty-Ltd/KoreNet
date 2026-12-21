using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Application.Services;

public interface IWorkflowService
{
    Task<JsonNode> ExecuteAsync(JsonNode payload, string correlationId, CancellationToken ct = default);
}

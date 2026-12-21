using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Core.Interfaces;

public interface IWorkspaceLiveGateway
{
    Task<JsonNode> GetDashboardAsync(string correlationId, CancellationToken ct = default);

    Task<JsonNode> ExecuteWorkflowAsync(JsonNode payload, string correlationId, CancellationToken ct = default);

    Task<JsonNode> RecordAccountingAsync(JsonNode payload, string correlationId, CancellationToken ct = default);

    Task<JsonNode> SubmitSignatureAsync(JsonNode payload, string correlationId, CancellationToken ct = default);
}

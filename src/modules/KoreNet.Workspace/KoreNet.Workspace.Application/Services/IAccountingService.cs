using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Application.Services;

public interface IAccountingService
{
    Task<JsonNode> RecordAsync(JsonNode payload, string correlationId, CancellationToken ct = default);
}

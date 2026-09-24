using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Application.Services;

public interface IWorkspaceDashboardService
{
    Task<JsonNode> GetDashboardAsync(string correlationId, CancellationToken ct = default);
}

using System.Text.Json.Nodes;

namespace KoreNet.Workspace.Core.FailGate;

public static class WorkspaceRequestGuard
{
    public static string RequireCorrelationId(string? correlationId)
    {
        if (string.IsNullOrWhiteSpace(correlationId))
        {
            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.MissingCorrelationId,
                "Missing required x-correlation-id header.",
                "unknown",
                400,
                "MEDIUM");
        }

        return correlationId.Trim();
    }

    public static JsonNode RequirePayload(JsonNode? payload, string correlationId)
    {
        if (payload is null)
        {
            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.MissingPayload,
                "Request payload is required.",
                correlationId,
                400,
                "MEDIUM");
        }

        return payload;
    }
}

using System.Text.Json;

namespace KoreNet.Approvals.Host.Services;

public sealed record GraphBusEnvelope
{
    public string? CorrelationId { get; init; }
    public string? Source { get; init; }
    public string? Topic { get; init; }
    public string? Timestamp { get; init; }
    public string? SubscriptionId { get; init; }
    public string? ChangeType { get; init; }
    public string? Resource { get; init; }
    public JsonElement? ResourceData { get; init; }
    public string? TenantId { get; init; }
    public string? SubscriptionExpirationDateTime { get; init; }

    public GraphChangeNotification ToNotification(string rawJson)
    {
        if (!string.Equals(Source, "mcp-graph-server", StringComparison.Ordinal)
            || !string.Equals(Topic, "korenet-graph-events", StringComparison.Ordinal)
            || string.IsNullOrWhiteSpace(SubscriptionId)
            || string.IsNullOrWhiteSpace(ChangeType)
            || string.IsNullOrWhiteSpace(Resource))
        {
            throw new ArgumentException("Invalid canonical korenet-graph-events envelope.");
        }

        return new GraphChangeNotification
        {
            ChangeType = ChangeType,
            Resource = Resource,
            SubscriptionId = SubscriptionId,
            TenantId = TenantId,
            ResourceDataJson = ResourceData?.GetRawText(),
            RawJson = rawJson
        };
    }
}
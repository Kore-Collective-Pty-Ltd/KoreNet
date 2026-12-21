using System.Text.Json;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// A single Microsoft Graph change notification (one element of the delivered
/// <c>{ "value": [ ... ] }</c> batch).
/// </summary>
public sealed record GraphChangeNotification
{
    public string? ChangeType { get; init; }
    public string? Resource { get; init; }
    public string? SubscriptionId { get; init; }
    public string? TenantId { get; init; }
    public string? ClientState { get; init; }
    public string? ResourceDataJson { get; init; }

    /// <summary>The raw JSON of this notification element, preserved for the audit trail.</summary>
    public string? RawJson { get; init; }

    /// <summary>
    /// Parses a delivered Graph payload into individual notifications. Accepts either a
    /// batch envelope <c>{ "value": [ ... ] }</c> or a single bare notification object.
    /// </summary>
    public static IReadOnlyList<GraphChangeNotification> ParseBatch(string json)
    {
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;

        if (root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty("value", out var value)
            && value.ValueKind == JsonValueKind.Array)
        {
            var list = new List<GraphChangeNotification>(value.GetArrayLength());
            foreach (var element in value.EnumerateArray())
            {
                list.Add(FromElement(element));
            }
            return list;
        }

        if (root.ValueKind == JsonValueKind.Object)
        {
            return [FromElement(root)];
        }

        return [];
    }

    private static GraphChangeNotification FromElement(JsonElement n) => new()
    {
        ChangeType = GetString(n, "changeType"),
        Resource = GetString(n, "resource"),
        SubscriptionId = GetString(n, "subscriptionId"),
        TenantId = GetString(n, "tenantId"),
        ClientState = GetString(n, "clientState"),
        ResourceDataJson = n.TryGetProperty("resourceData", out var rd) && rd.ValueKind != JsonValueKind.Null
            ? rd.GetRawText()
            : null,
        RawJson = n.GetRawText()
    };

    private static string? GetString(JsonElement e, string name) =>
        e.TryGetProperty(name, out var p) && p.ValueKind == JsonValueKind.String ? p.GetString() : null;
}

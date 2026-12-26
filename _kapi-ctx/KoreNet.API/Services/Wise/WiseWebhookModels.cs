using System.Globalization;
using System.Text.Json;

namespace KoreNet.API.Services.Wise;

public static class WiseWebhookReceiptStatus
{
    public const string Received = "RECEIVED";
    public const string Processing = "PROCESSING";
    public const string Applied = "APPLIED";
    public const string Quarantined = "QUARANTINED";
    public const string HeldOutOfOrder = "HELD_OUT_OF_ORDER";
    public const string HeldForProviderQuery = "HELD_FOR_PROVIDER_QUERY";
    public const string Failed = "FAILED";
}

/// <summary>Durable record of one inbound Wise webhook delivery, written before the 2xx.</summary>
public sealed class WiseWebhookReceipt
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string? DeliveryId { get; set; }
    public string PayloadSha256 { get; set; } = string.Empty;
    public bool SignatureVerified { get; set; }
    public bool IsTest { get; set; }
    public string? EventType { get; set; }
    public string? SubscriptionId { get; set; }
    public string? SchemaVersion { get; set; }
    public string? ProfileId { get; set; }
    public string? ResourceType { get; set; }
    public string? ResourceId { get; set; }
    public string? ProviderStatus { get; set; }
    public DateTimeOffset? OccurredAt { get; set; }
    public DateTimeOffset? SentAt { get; set; }
    public string RawBody { get; set; } = string.Empty;
    public DateTimeOffset ReceivedAt { get; set; } = DateTimeOffset.UtcNow;
    public string Status { get; set; } = WiseWebhookReceiptStatus.Received;
    public string? StatusReason { get; set; }
    /// <summary>Set at ingress when the receipt must be quarantined (e.g. MALFORMED_JSON, DELIVERY_ID_CONFLICT).</summary>
    public string? IngressReason { get; set; }
    public string? CorrelationId { get; set; }
    public string? TargetState { get; set; }
    public int Attempts { get; set; }
}

public sealed record WiseWebhookRecordResult(bool IsDuplicate, Guid ReceiptId, string Status);

/// <summary>Normalized internal event envelope published for downstream consumers.</summary>
public sealed record WiseWebhookEnvelope(
    string EventId,
    string EventType,
    string Provider,
    string? ProfileId,
    string? ResourceId,
    string? CorrelationId,
    DateTimeOffset? OccurredAt,
    DateTimeOffset ReceivedAt,
    bool SignatureVerified,
    string PayloadSha256,
    decimal? Amount,
    string? Currency,
    string? ProviderStatus,
    string? TargetState,
    string EvidenceRef);

/// <summary>Extracts the fields KoreNet needs from a Wise v2 event body.</summary>
public static class WiseWebhookEventParser
{
    public static void Populate(WiseWebhookReceipt receipt, JsonElement root)
    {
        receipt.EventType = Str(root, "event_type") ?? Str(root, "eventType");
        receipt.SubscriptionId = Str(root, "subscription_id");
        receipt.SchemaVersion = Str(root, "schema_version");
        receipt.SentAt = Time(root, "sent_at");

        if (!root.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object) return;

        if (data.TryGetProperty("resource", out var resource) && resource.ValueKind == JsonValueKind.Object)
        {
            receipt.ResourceType = Str(resource, "type");
            receipt.ResourceId = Str(resource, "id");
            receipt.ProfileId = Str(resource, "profile_id");
        }

        receipt.ProviderStatus = Str(data, "current_state");
        receipt.OccurredAt = Time(data, "occurred_at");
    }

    public static (decimal? Amount, string? Currency) Money(JsonElement root)
    {
        if (!root.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object)
            return (null, null);
        decimal? amount = data.TryGetProperty("amount", out var a) && a.ValueKind == JsonValueKind.Number
            ? a.GetDecimal()
            : null;
        return (amount, Str(data, "currency")?.ToUpperInvariant());
    }

    private static string? Str(JsonElement e, string name)
    {
        if (!e.TryGetProperty(name, out var v)) return null;
        return v.ValueKind switch
        {
            JsonValueKind.String => v.GetString(),
            JsonValueKind.Number => v.GetRawText(),
            _ => null,
        };
    }

    private static DateTimeOffset? Time(JsonElement e, string name) =>
        DateTimeOffset.TryParse(Str(e, name), CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out var t)
            ? t
            : null;
}

/// <summary>
/// Maps Wise transfer states onto the canonical settlement states. No Wise
/// state maps to FINAL or SPENDABLE: those need ledger posting and a 0.00
/// reconciliation variance, which a webhook cannot prove.
/// </summary>
public static class WiseTransferStateMap
{
    public static string? ToTargetState(string? wiseState) => wiseState?.Trim().ToLowerInvariant() switch
    {
        "incoming_payment_waiting" or "incoming_payment_initiated" or "waiting_recipient_input_to_proceed" => "SUBMITTED",
        "processing" or "funds_converted" => "ACCEPTED",
        "outgoing_payment_sent" => "SETTLEMENT_PENDING",
        "cancelled" or "funds_refunded" or "bounced_back" or "charged_back" => "RETURNED",
        _ => null,
    };
}

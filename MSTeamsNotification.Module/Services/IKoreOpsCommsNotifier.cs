namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Outbound notifier for KoreOps operational communications. Posts new
/// Adaptive Card activities to a Teams channel using a configured Bot
/// Framework identity. This is distinct from
/// <see cref="ITeamsThreadReplyService"/>, which posts HTML replies into an
/// existing thread.
/// </summary>
public interface IKoreOpsCommsNotifier
{
    /// <summary>
    /// Posts an Adaptive Card (supplied as a serializable object graph) to the
    /// given channel as a new root message.
    /// </summary>
    Task<KoreOpsCommsSendResult> SendAdaptiveCardToChannelAsync(
        string teamId,
        string channelId,
        object adaptiveCard,
        string? summary = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Posts an Adaptive Card (supplied as raw JSON) to the given channel as a
    /// new root message. The JSON must be a single Adaptive Card object.
    /// </summary>
    Task<KoreOpsCommsSendResult> SendAdaptiveCardJsonToChannelAsync(
        string teamId,
        string channelId,
        string adaptiveCardJson,
        string? summary = null,
        string? correlationId = null,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Result of a KoreOps Comms channel post. <see cref="Sent"/> is the single
/// source of truth for success; <see cref="MessageId"/> is the Connector activity
/// id when known, and <see cref="Detail"/> carries the failure reason on a
/// non-success outcome.
/// </summary>
public sealed record KoreOpsCommsSendResult(
    bool Sent,
    int StatusCode,
    string? MessageId,
    string? Detail)
{
    /// <summary>Delivery surface which produced the receipt (MicrosoftGraph or BotConnector).</summary>
    public string? DeliveryProvider { get; init; }

    /// <summary>Provider message/activity id returned by the accepted delivery call.</summary>
    public string? DeliveryReceiptId { get; init; }

    /// <summary>Machine receipt state. GRAPH_ACCEPTED means Graph returned a message resource.</summary>
    public string? DeliveryReceiptStatus { get; init; }

    /// <summary>UTC timestamp supplied by Graph/Teams for the accepted message, when present.</summary>
    public string? DeliveryReceiptTimestampUtc { get; init; }

    /// <summary>Teams web URL for the delivered message, when the provider returns it.</summary>
    public string? DeliveryReceiptWebUrl { get; init; }

    /// <summary>Graph/Connector request id or client-request-id correlated with the delivery call.</summary>
    public string? DeliveryRequestId { get; init; }

    public static KoreOpsCommsSendResult Success(int statusCode, string? messageId) =>
        new(true, statusCode, messageId, null);

    public static KoreOpsCommsSendResult Failure(int statusCode, string detail) =>
        new(false, statusCode, null, detail);
}

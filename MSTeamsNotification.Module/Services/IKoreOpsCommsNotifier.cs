namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Outbound notifier for the <c>KoreOps Comms</c> Teams app (Entra app
/// <c>806affba-91cf-427b-b5bd-2442e24b4961</c>, the KoreNet Email Service
/// identity). Posts <b>new</b> Adaptive Card messages to a Teams channel via
/// app-only Microsoft Graph using the <c>ChannelMessage.Send.Group</c>
/// resource-specific consent declared in the KoreOps Comms manifest. This is
/// distinct from <see cref="ITeamsThreadReplyService"/>, which posts HTML
/// <i>replies</i> into an existing thread.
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
/// source of truth for success; <see cref="MessageId"/> is the Graph message
/// id when known, and <see cref="Detail"/> carries the failure reason on a
/// non-success outcome.
/// </summary>
public sealed record KoreOpsCommsSendResult(
    bool Sent,
    int StatusCode,
    string? MessageId,
    string? Detail)
{
    public static KoreOpsCommsSendResult Success(int statusCode, string? messageId) =>
        new(true, statusCode, messageId, null);

    public static KoreOpsCommsSendResult Failure(int statusCode, string detail) =>
        new(false, statusCode, null, detail);
}

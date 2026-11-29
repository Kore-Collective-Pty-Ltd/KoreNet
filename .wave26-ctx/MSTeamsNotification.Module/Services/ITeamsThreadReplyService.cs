namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Posts a reply into an existing Microsoft Teams channel thread via the
/// Microsoft Graph API
/// (<c>POST /teams/{team-id}/channels/{channel-id}/messages/{message-id}/replies</c>),
/// so webhook-triggered lifecycle updates for a Linear-backed NCD issuance
/// ticket land as a threaded reply to the original adaptive card rather
/// than as a new top-level channel message.
///
/// This is distinct from <see cref="ITeamsNotificationService"/> which
/// drives outbound webhook-based notifications. Replies use a client-credentials
/// Graph token plus per-team RSC <c>ChannelMessage.Send.Group</c> (declared in
/// the Teams app manifest; consented when the bot is installed in the team).
/// Entra delegated <c>ChannelMessage.Send</c> is not used on this path. Requires a
/// known <c>TeamId</c> / <c>ChannelId</c> / <c>RootMessageId</c> tuple, which
/// <see cref="Common.Fabric.Tickets.TeamsThreadReference"/> carries through
/// from the original bot invocation.
/// </summary>
public interface ITeamsThreadReplyService
{
    /// <summary>
    /// Post an HTML-formatted reply into the supplied Teams thread.
    /// </summary>
    /// <param name="teamId">Microsoft Teams team (group) id.</param>
    /// <param name="channelId">
    /// Teams channel id (the <c>19:...@thread.tacv2</c> form).
    /// </param>
    /// <param name="rootMessageId">
    /// Id of the message that anchors the thread — replies are posted to
    /// <c>/messages/{rootMessageId}/replies</c>.
    /// </param>
    /// <param name="title">
    /// Short bold heading prepended to the reply body (e.g. the
    /// <c>Linear update: KOR-42</c> summary line).
    /// </param>
    /// <param name="body">Markdown / plain text body of the reply.</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    /// <returns><c>true</c> if the reply was accepted by Graph; <c>false</c>
    /// on configuration gaps, auth failure, or non-2xx responses (logged).
    /// </returns>
    Task<bool> PostReplyAsync(
        string teamId,
        string channelId,
        string rootMessageId,
        string title,
        string body,
        CancellationToken cancellationToken = default);
}

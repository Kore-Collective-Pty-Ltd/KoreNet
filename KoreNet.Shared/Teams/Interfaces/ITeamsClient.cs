using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Teams client operations.
/// Abstracts Microsoft Graph API interactions for Teams messaging.
/// </summary>
public interface ITeamsClient
{
    /// <summary>
    /// Posts a message to a Teams channel.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="content">Message content (HTML or plain text)</param>
    /// <param name="importance">Message importance (normal, high, urgent)</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Message post response with message ID</returns>
    Task<TeamsMessagePostResponse> PostMessageAsync(
        string teamId,
        string channelId,
        string content,
        string importance = "normal",
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Replies to an existing message thread.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="parentMessageId">Parent message ID (thread root)</param>
    /// <param name="content">Reply content</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Message post response with reply ID</returns>
    Task<TeamsMessagePostResponse> ReplyToThreadAsync(
        string teamId,
        string channelId,
        string parentMessageId,
        string content,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Posts an Adaptive Card to a Teams channel.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="adaptiveCardJson">Adaptive Card JSON</param>
    /// <param name="fallbackText">Fallback text for clients that don't support cards</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Message post response with message ID</returns>
    Task<TeamsMessagePostResponse> PostAdaptiveCardAsync(
        string teamId,
        string channelId,
        string adaptiveCardJson,
        string fallbackText,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Replies to a thread with an Adaptive Card.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="parentMessageId">Parent message ID (thread root)</param>
    /// <param name="adaptiveCardJson">Adaptive Card JSON</param>
    /// <param name="fallbackText">Fallback text</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Message post response with reply ID</returns>
    Task<TeamsMessagePostResponse> ReplyWithAdaptiveCardAsync(
        string teamId,
        string channelId,
        string parentMessageId,
        string adaptiveCardJson,
        string fallbackText,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Updates an existing message.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="messageId">Message ID to update</param>
    /// <param name="content">New content</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Success status</returns>
    Task<bool> UpdateMessageAsync(
        string teamId,
        string channelId,
        string messageId,
        string content,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets channel information.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="channelId">Channel ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Channel information</returns>
    Task<ChannelInfo?> GetChannelInfoAsync(
        string teamId,
        string channelId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Lists channels in a team.
    /// </summary>
    /// <param name="teamId">Team ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of channels</returns>
    Task<IReadOnlyList<ChannelInfo>> ListChannelsAsync(
        string teamId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if the client is healthy and can connect to Teams.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Health status</returns>
    Task<bool> IsHealthyAsync(CancellationToken cancellationToken = default);
}

/// <summary>
/// Channel information DTO.
/// </summary>
public sealed class ChannelInfo
{
    /// <summary>
    /// Channel ID
    /// </summary>
    public string Id { get; set; } = string.Empty;

    /// <summary>
    /// Channel display name
    /// </summary>
    public string DisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Channel description
    /// </summary>
    public string? Description { get; set; }

    /// <summary>
    /// Web URL to the channel
    /// </summary>
    public string? WebUrl { get; set; }

    /// <summary>
    /// Whether this is the general channel
    /// </summary>
    public bool IsGeneral { get; set; }
}

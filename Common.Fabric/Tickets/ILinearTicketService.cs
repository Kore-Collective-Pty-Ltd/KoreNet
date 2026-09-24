namespace Common.Fabric.Tickets;

/// <summary>
/// Service for opening tickets in Linear on behalf of the NCD issuance
/// orchestrator (or other korenet flows) and for correlating them back to
/// the Teams thread that triggered them.
/// </summary>
public interface ILinearTicketService
{
    /// <summary>Create a Linear issue for an NCD issuance event.</summary>
    /// <param name="request">Issue request carrying the originating event + Teams thread details.</param>
    /// <param name="cancellationToken">Cancellation token.</param>
    /// <returns>The created Linear ticket, or a failure outcome.</returns>
    Task<LinearTicketOutcome> CreateNcdIssuanceTicketAsync(
        LinearTicketRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Look up the Teams message correlation stored for a given Linear
    /// issue id, used by the webhook receiver to reply into the right
    /// thread when the ticket changes state.
    /// </summary>
    Task<TeamsThreadReference?> GetTeamsThreadForIssueAsync(
        string linearIssueId,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Request envelope for <see cref="ILinearTicketService.CreateNcdIssuanceTicketAsync"/>.
/// </summary>
public sealed record LinearTicketRequest(
    string Team,
    string Title,
    string Description,
    string CorrelationId,
    string RecordId,
    string EvidencePath,
    TeamsThreadReference? TeamsThread,
    IReadOnlyList<string>? Labels = null);

/// <summary>
/// Stable Teams conversation coordinates (team + channel + root message)
/// needed to post a reply when a Linear ticket changes state.
/// </summary>
public sealed record TeamsThreadReference(
    string TeamId,
    string ChannelId,
    string RootMessageId);

/// <summary>Outcome of a Linear ticket-creation attempt.</summary>
public sealed record LinearTicketOutcome(
    bool Succeeded,
    string? IssueId,
    string? IssueIdentifier,
    string? IssueUrl,
    string? FailureReason);

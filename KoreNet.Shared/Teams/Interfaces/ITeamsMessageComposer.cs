using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for composing Teams messages in the standard KoreNet format.
/// Ensures consistent, human-readable, compliance-safe messaging.
/// </summary>
public interface ITeamsMessageComposer
{
    /// <summary>
    /// Composes the root case thread message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="eventDto">Triggering event</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeRootCaseMessage(TeamsCaseDto caseDto, KoreNetEventDto eventDto);

    /// <summary>
    /// Composes an update message for a case thread.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="updateSummary">Summary of what changed</param>
    /// <param name="delta">Specific changes</param>
    /// <param name="nextAction">Recommended next action</param>
    /// <param name="evidenceRefs">Evidence references</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeUpdateMessage(
        TeamsCaseDto caseDto,
        string updateSummary,
        string delta,
        string nextAction,
        IEnumerable<string>? evidenceRefs = null);

    /// <summary>
    /// Composes an approval request message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="approvalDto">Approval data</param>
    /// <param name="requestedBy">Actor who requested approval</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeApprovalRequestMessage(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string requestedBy);

    /// <summary>
    /// Composes an execution started message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="executorDisplayName">Executor name</param>
    /// <param name="lickVerified">Whether LICK was verified</param>
    /// <param name="actionName">Action being executed</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeExecutionMessage(
        TeamsCaseDto caseDto,
        string executorDisplayName,
        bool lickVerified,
        string actionName,
        Guid correlationId);

    /// <summary>
    /// Composes a resolution message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="finalMilestone">Final milestone (VISIBLE or SPENDABLE)</param>
    /// <param name="proofRef">Proof reference</param>
    /// <param name="closedBy">Who closed the case</param>
    /// <param name="timeToResolve">Time taken to resolve</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeResolutionMessage(
        TeamsCaseDto caseDto,
        string finalMilestone,
        string proofRef,
        string closedBy,
        TimeSpan timeToResolve);

    /// <summary>
    /// Composes an error message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="errorSummary">Error summary (no sensitive details)</param>
    /// <param name="nextAction">Recommended next action</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeErrorMessage(
        TeamsCaseDto caseDto,
        string errorSummary,
        string nextAction);

    /// <summary>
    /// Composes a trace completed message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="packUrl">Escalation pack URL</param>
    /// <param name="currentMilestone">Current milestone</param>
    /// <param name="summary">Trace summary</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeTraceCompletedMessage(
        TeamsCaseDto caseDto,
        string packUrl,
        string currentMilestone,
        string summary);

    /// <summary>
    /// Composes an escalation message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="targetBank">Target bank for escalation</param>
    /// <param name="packUrl">Escalation pack URL</param>
    /// <param name="escalationNote">Optional escalation note</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeEscalationMessage(
        TeamsCaseDto caseDto,
        string targetBank,
        string packUrl,
        string? escalationNote = null);

    /// <summary>
    /// Composes an approval decision message.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="decisionDto">Decision data</param>
    /// <param name="approvalDto">Approval data</param>
    /// <returns>Formatted message HTML</returns>
    string ComposeApprovalDecisionMessage(
        TeamsCaseDto caseDto,
        TeamsApprovalDecisionDto decisionDto,
        TeamsApprovalDto approvalDto);

    /// <summary>
    /// Formats a severity badge.
    /// </summary>
    /// <param name="severity">Severity level</param>
    /// <returns>Formatted severity string</returns>
    string FormatSeverity(string severity);

    /// <summary>
    /// Formats a case ID for display (short form).
    /// </summary>
    /// <param name="caseId">Full case ID</param>
    /// <returns>Short case ID</returns>
    string FormatCaseIdShort(Guid caseId);

    /// <summary>
    /// Formats an amount with currency.
    /// </summary>
    /// <param name="amount">Amount</param>
    /// <param name="currency">Currency code</param>
    /// <returns>Formatted amount string</returns>
    string FormatAmount(decimal amount, string currency);

    /// <summary>
    /// Redacts sensitive information from a string.
    /// </summary>
    /// <param name="input">Input string</param>
    /// <returns>Redacted string</returns>
    string RedactSensitiveInfo(string input);

    /// <summary>
    /// Formats an account number showing only last 4 digits.
    /// </summary>
    /// <param name="accountNumber">Full account number</param>
    /// <returns>Masked account number</returns>
    string FormatAccountLast4(string accountNumber);
}

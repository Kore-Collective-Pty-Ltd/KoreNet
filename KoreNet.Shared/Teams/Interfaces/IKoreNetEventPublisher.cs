using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for publishing KoreNet events to the message bus.
/// </summary>
public interface IKoreNetEventPublisher
{
    /// <summary>
    /// Publishes a KoreNet event to the message bus.
    /// </summary>
    /// <param name="eventDto">Event to publish</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishEventAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a payment limbo detected event.
    /// </summary>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="uetr">Universal End-to-End Transaction Reference</param>
    /// <param name="trn">Transaction Reference Number</param>
    /// <param name="bank">Bank identifier</param>
    /// <param name="amount">Transaction amount</param>
    /// <param name="currency">Currency code</param>
    /// <param name="currentMilestone">Current payment milestone</param>
    /// <param name="summary">Human-readable summary</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishPaymentLimboDetectedAsync(
        Guid koreId,
        Guid? uetr,
        string? trn,
        string bank,
        decimal amount,
        string currency,
        string currentMilestone,
        string summary,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a payment state changed event.
    /// </summary>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="uetr">Universal End-to-End Transaction Reference</param>
    /// <param name="trn">Transaction Reference Number</param>
    /// <param name="bank">Bank identifier</param>
    /// <param name="previousMilestone">Previous payment milestone</param>
    /// <param name="newMilestone">New payment milestone</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishPaymentStateChangedAsync(
        Guid koreId,
        Guid? uetr,
        string? trn,
        string bank,
        string previousMilestone,
        string newMilestone,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a case created event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="bank">Bank identifier</param>
    /// <param name="severity">Severity level</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishCaseCreatedAsync(
        Guid caseId,
        Guid koreId,
        string bank,
        string severity,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a case resolved event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="resolution">Resolution details</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishCaseResolvedAsync(
        Guid caseId,
        Guid koreId,
        string resolution,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes an approval requested event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="approvalId">Approval ID</param>
    /// <param name="actionName">Action requiring approval</param>
    /// <param name="requiredGroups">Required approval groups</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishApprovalRequestedAsync(
        Guid caseId,
        Guid approvalId,
        string actionName,
        IEnumerable<string> requiredGroups,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes an approval completed event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="approvalId">Approval ID</param>
    /// <param name="status">Final approval status</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishApprovalCompletedAsync(
        Guid caseId,
        Guid approvalId,
        string status,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a Sentinel execution started event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="executionId">Execution ID</param>
    /// <param name="actionName">Action being executed</param>
    /// <param name="actorId">Executor ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishSentinelExecutionStartedAsync(
        Guid caseId,
        Guid executionId,
        string actionName,
        string actorId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a Sentinel execution completed event.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="executionId">Execution ID</param>
    /// <param name="result">Execution result</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishSentinelExecutionCompletedAsync(
        Guid caseId,
        Guid executionId,
        string result,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a funds visible event.
    /// </summary>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="bank">Bank identifier</param>
    /// <param name="proofRef">Proof reference</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishFundsVisibleAsync(
        Guid koreId,
        string bank,
        string proofRef,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a funds spendable event.
    /// </summary>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="bank">Bank identifier</param>
    /// <param name="proofRef">Proof reference</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task PublishFundsSpendableAsync(
        Guid koreId,
        string bank,
        string proofRef,
        CancellationToken cancellationToken = default);
}

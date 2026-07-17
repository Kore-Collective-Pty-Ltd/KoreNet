using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Service interface for the escalation engine.
/// Manages escalation tasks, tier progression, and artifact generation.
/// </summary>
public interface IEscalationEngine
{
    /// <summary>
    /// Create an escalation task for a transaction.
    /// </summary>
    /// <param name="request">Escalation task creation request</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Created escalation task</returns>
    Task<EscalationTask> CreateEscalationTaskAsync(
        CreateEscalationTaskRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Process pending escalation tasks.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of processed task results</returns>
    Task<IReadOnlyList<EscalationTaskResult>> ProcessPendingTasksAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Escalate a transaction to the next tier.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="reason">Reason for escalation</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Result of the escalation</returns>
    Task<EscalationResult> EscalateToNextTierAsync(
        Guid transactionId,
        string reason,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get the current escalation tier for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Current escalation tier (0-5)</returns>
    Task<int> GetCurrentTierAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get all escalation tasks for a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>List of escalation tasks</returns>
    Task<IReadOnlyList<EscalationTask>> GetTasksForTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Complete an escalation task.
    /// </summary>
    /// <param name="taskId">Task ID</param>
    /// <param name="completionNotes">Completion notes</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Updated escalation task</returns>
    Task<EscalationTask> CompleteTaskAsync(
        Guid taskId,
        string completionNotes,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Approve an escalation task that requires human approval.
    /// </summary>
    /// <param name="taskId">Task ID</param>
    /// <param name="approvedBy">Approver identity</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Updated escalation task</returns>
    Task<EscalationTask> ApproveTaskAsync(
        Guid taskId,
        string approvedBy,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Get escalation tier configuration.
    /// </summary>
    /// <param name="tier">Tier number (0-5)</param>
    /// <returns>Tier configuration</returns>
    EscalationTierConfig GetTierConfig(int tier);
}

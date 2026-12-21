using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Service interface for the deterministic state transition engine.
/// Evaluates evidence and determines valid state transitions.
/// </summary>
public interface IStateTransitionEngine
{
    /// <summary>
    /// Evaluate a transaction for possible state transitions based on available evidence.
    /// </summary>
    /// <param name="transactionId">Transaction ID to evaluate</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Result of the evaluation including any state transition</returns>
    Task<StateTransitionResult> EvaluateTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Evaluate a specific piece of evidence for state transition eligibility.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="evidenceId">Evidence ID to evaluate</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Result of the evaluation</returns>
    Task<StateTransitionResult> EvaluateEvidenceAsync(
        Guid transactionId,
        Guid evidenceId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Check if a state transition is valid based on current state and evidence.
    /// </summary>
    /// <param name="currentState">Current transaction state</param>
    /// <param name="targetState">Target state</param>
    /// <param name="evidenceType">Type of evidence triggering transition</param>
    /// <returns>True if transition is valid</returns>
    bool IsValidTransition(
        TransactionState currentState,
        TransactionState targetState,
        EvidenceType evidenceType);

    /// <summary>
    /// Get the target state for a given current state and evidence type.
    /// </summary>
    /// <param name="currentState">Current transaction state</param>
    /// <param name="evidenceType">Type of evidence</param>
    /// <returns>Target state if transition is valid, null otherwise</returns>
    TransactionState? GetTargetState(
        TransactionState currentState,
        EvidenceType evidenceType);

    /// <summary>
    /// Apply a state transition to a transaction.
    /// </summary>
    /// <param name="transactionId">Transaction ID</param>
    /// <param name="targetState">Target state</param>
    /// <param name="evidenceId">Evidence ID triggering the transition</param>
    /// <param name="trigger">Trigger description</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>The created state transition record</returns>
    Task<TransactionStateTransition> ApplyTransitionAsync(
        Guid transactionId,
        TransactionState targetState,
        Guid? evidenceId,
        string trigger,
        CancellationToken cancellationToken = default);
}

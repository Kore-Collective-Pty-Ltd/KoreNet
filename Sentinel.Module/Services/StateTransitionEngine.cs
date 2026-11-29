using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Production implementation of the deterministic state transition engine.
/// Evaluates evidence and determines valid state transitions.
/// NO state changes without evidence OR system-generated TIMEOUT_BREACH.
/// </summary>
public class StateTransitionEngine : IStateTransitionEngine
{
    private readonly FabricDbContext _dbContext;
    private readonly ILogger<StateTransitionEngine> _logger;

    // Deterministic state transition rules
    private static readonly Dictionary<(TransactionState, EvidenceType), TransactionState> TransitionRules = new()
    {
        // CREATED → SUBMITTED: internal submission event
        { (TransactionState.CREATED, EvidenceType.BANK_ACK), TransactionState.SUBMITTED },
        { (TransactionState.CREATED, EvidenceType.PROVIDER_ACK), TransactionState.SUBMITTED },

        // SUBMITTED → BANK_ACCEPTED: BANK_ACK | PROVIDER_ACK | SWIFT_GPI_ACK
        { (TransactionState.SUBMITTED, EvidenceType.BANK_ACK), TransactionState.BANK_ACCEPTED },
        { (TransactionState.SUBMITTED, EvidenceType.PROVIDER_ACK), TransactionState.BANK_ACCEPTED },
        { (TransactionState.SUBMITTED, EvidenceType.SWIFT_GPI_ACK), TransactionState.BANK_ACCEPTED },

        // BANK_ACCEPTED → IN_CLEARING: inferred or explicit clearing ack
        { (TransactionState.BANK_ACCEPTED, EvidenceType.BANK_ACK), TransactionState.IN_CLEARING },
        { (TransactionState.BANK_ACCEPTED, EvidenceType.SWIFT_GPI_ACK), TransactionState.IN_CLEARING },
        { (TransactionState.BANK_ACCEPTED, EvidenceType.PROVIDER_ACK), TransactionState.IN_CLEARING },

        // IN_CLEARING → CREDITED: MT910 | CAMT054 | PROVIDER_CREDIT_ACK
        { (TransactionState.IN_CLEARING, EvidenceType.MT910), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.CAMT054), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.PROVIDER_CREDIT_ACK), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.FEDWIRE_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.SEPA_SCT_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.RTGS_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.MANUAL_CREDIT_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.UMA_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.PAYSTACK_CONFIRM), TransactionState.CREDITED },
        { (TransactionState.IN_CLEARING, EvidenceType.STRIPE_CONFIRM), TransactionState.CREDITED },

        // CREDITED → FINAL: MT950 | CAMT053 | PROVIDER_SETTLED_ACK
        { (TransactionState.CREDITED, EvidenceType.MT950), TransactionState.FINAL },
        { (TransactionState.CREDITED, EvidenceType.CAMT053), TransactionState.FINAL },
        { (TransactionState.CREDITED, EvidenceType.PROVIDER_SETTLED_ACK), TransactionState.FINAL },
        { (TransactionState.CREDITED, EvidenceType.STATEMENT_LINE), TransactionState.FINAL },

        // Rejection handling
        { (TransactionState.SUBMITTED, EvidenceType.REJECTION_NOTICE), TransactionState.REJECTED },
        { (TransactionState.BANK_ACCEPTED, EvidenceType.REJECTION_NOTICE), TransactionState.REJECTED },
        { (TransactionState.IN_CLEARING, EvidenceType.REJECTION_NOTICE), TransactionState.REJECTED },

        // Return handling
        { (TransactionState.CREDITED, EvidenceType.RETURN_NOTICE), TransactionState.RETURNED },
        { (TransactionState.FINAL, EvidenceType.RETURN_NOTICE), TransactionState.RETURNED },

        // Compliance hold
        { (TransactionState.SUBMITTED, EvidenceType.COMPLIANCE_HOLD), TransactionState.FROZEN },
        { (TransactionState.BANK_ACCEPTED, EvidenceType.COMPLIANCE_HOLD), TransactionState.FROZEN },
        { (TransactionState.IN_CLEARING, EvidenceType.COMPLIANCE_HOLD), TransactionState.FROZEN },
    };

    public StateTransitionEngine(
        FabricDbContext dbContext,
        ILogger<StateTransitionEngine> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<StateTransitionResult> EvaluateTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Evaluating transaction {TransactionId} for state transitions", transactionId);

        var transaction = await _dbContext.SentinelTransactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            return new StateTransitionResult
            {
                TransitionOccurred = false,
                ErrorMessage = $"Transaction {transactionId} not found"
            };
        }

        // Get all qualifying evidence that hasn't been used for transition
        var qualifyingEvidence = await _dbContext.SentinelExternalObservations
            .Where(o => o.TransactionId == transactionId && o.QualifiesForTransition)
            .OrderBy(o => o.ObservedAt)
            .ToListAsync(cancellationToken);

        foreach (var evidence in qualifyingEvidence)
        {
            var targetState = GetTargetState(transaction.CurrentState, evidence.EvidenceType);
            if (targetState.HasValue)
            {
                // Check if this evidence has already been used for a transition
                var alreadyUsed = await _dbContext.SentinelStateTransitions
                    .AnyAsync(t => t.EvidenceId == evidence.Id, cancellationToken);

                if (!alreadyUsed)
                {
                    return await ApplyTransitionInternalAsync(
                        transaction,
                        targetState.Value,
                        evidence.Id,
                        null,
                        $"Evidence: {evidence.EvidenceType}",
                        cancellationToken);
                }
            }
        }

        return new StateTransitionResult
        {
            TransitionOccurred = false,
            PreviousState = transaction.CurrentState
        };
    }

    /// <inheritdoc />
    public async Task<StateTransitionResult> EvaluateEvidenceAsync(
        Guid transactionId,
        Guid evidenceId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation(
            "Evaluating evidence {EvidenceId} for transaction {TransactionId}",
            evidenceId, transactionId);

        var transaction = await _dbContext.SentinelTransactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            return new StateTransitionResult
            {
                TransitionOccurred = false,
                ErrorMessage = $"Transaction {transactionId} not found"
            };
        }

        var evidence = await _dbContext.SentinelExternalObservations
            .FirstOrDefaultAsync(o => o.Id == evidenceId, cancellationToken);

        if (evidence == null)
        {
            return new StateTransitionResult
            {
                TransitionOccurred = false,
                ErrorMessage = $"Evidence {evidenceId} not found"
            };
        }

        var targetState = GetTargetState(transaction.CurrentState, evidence.EvidenceType);
        if (!targetState.HasValue)
        {
            _logger.LogInformation(
                "Evidence {EvidenceType} does not qualify for transition from state {CurrentState}",
                evidence.EvidenceType, transaction.CurrentState);

            return new StateTransitionResult
            {
                TransitionOccurred = false,
                PreviousState = transaction.CurrentState
            };
        }

        // Check if this evidence has already been used
        var alreadyUsed = await _dbContext.SentinelStateTransitions
            .AnyAsync(t => t.EvidenceId == evidenceId, cancellationToken);

        if (alreadyUsed)
        {
            _logger.LogInformation(
                "Evidence {EvidenceId} has already been used for a transition",
                evidenceId);

            return new StateTransitionResult
            {
                TransitionOccurred = false,
                PreviousState = transaction.CurrentState
            };
        }

        return await ApplyTransitionInternalAsync(
            transaction,
            targetState.Value,
            evidenceId,
            null,
            $"Evidence: {evidence.EvidenceType}",
            cancellationToken);
    }

    /// <inheritdoc />
    public bool IsValidTransition(
        TransactionState currentState,
        TransactionState targetState,
        EvidenceType evidenceType)
    {
        var key = (currentState, evidenceType);
        return TransitionRules.TryGetValue(key, out var expectedTarget) && expectedTarget == targetState;
    }

    /// <inheritdoc />
    public TransactionState? GetTargetState(
        TransactionState currentState,
        EvidenceType evidenceType)
    {
        var key = (currentState, evidenceType);
        return TransitionRules.TryGetValue(key, out var targetState) ? targetState : null;
    }

    /// <inheritdoc />
    public async Task<TransactionStateTransition> ApplyTransitionAsync(
        Guid transactionId,
        TransactionState targetState,
        Guid? evidenceId,
        string trigger,
        CancellationToken cancellationToken = default)
    {
        var transaction = await _dbContext.SentinelTransactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            throw new InvalidOperationException($"Transaction {transactionId} not found");
        }

        var result = await ApplyTransitionInternalAsync(
            transaction,
            targetState,
            evidenceId,
            null,
            trigger,
            cancellationToken);

        if (!result.TransitionOccurred || !result.TransitionId.HasValue)
        {
            throw new InvalidOperationException(result.ErrorMessage ?? "Transition failed");
        }

        return await _dbContext.SentinelStateTransitions
            .FirstAsync(t => t.Id == result.TransitionId.Value, cancellationToken);
    }

    private async Task<StateTransitionResult> ApplyTransitionInternalAsync(
        SentinelTransaction transaction,
        TransactionState targetState,
        Guid? evidenceId,
        Guid? timeoutEvidenceId,
        string trigger,
        CancellationToken cancellationToken)
    {
        var previousState = transaction.CurrentState;
        var newStateVersion = transaction.StateVersion + 1;

        _logger.LogInformation(
            "Applying transition for transaction {TransactionId}: {FromState} → {ToState} (trigger: {Trigger})",
            transaction.Id, previousState, targetState, trigger);

        // Get previous transition hash for chain integrity
        var previousTransition = await _dbContext.SentinelStateTransitions
            .Where(t => t.TransactionId == transaction.Id)
            .OrderByDescending(t => t.StateVersion)
            .FirstOrDefaultAsync(cancellationToken);

        var previousRecordHash = previousTransition?.RecordHash;

        // Create state transition record
        var transition = new TransactionStateTransition
        {
            Id = Guid.NewGuid(),
            TransactionId = transaction.Id,
            FromState = previousState,
            ToState = targetState,
            StateVersion = newStateVersion,
            EvidenceId = evidenceId,
            TimeoutEvidenceId = timeoutEvidenceId,
            Trigger = trigger,
            Actor = "SENTINEL_ENGINE",
            TransitionedAt = DateTime.UtcNow,
            CorrelationId = transaction.CorrelationId,
            PreviousRecordHash = previousRecordHash
        };

        // Compute record hash for integrity
        transition.RecordHash = ComputeTransitionHash(transition);

        _dbContext.SentinelStateTransitions.Add(transition);

        // Update transaction state (optimistic concurrency via StateVersion)
        transaction.CurrentState = targetState;
        transaction.StateVersion = newStateVersion;
        transaction.UpdatedAt = DateTime.UtcNow;

        // Create STATE_CHANGED sentinel event
        var sentinelEvent = new SentinelEvent
        {
            Id = Guid.NewGuid(),
            TransactionId = transaction.Id,
            EventType = SentinelEventType.STATE_CHANGED,
            Severity = Severity.INFO,
            OccurredAt = DateTime.UtcNow,
            Description = $"State changed: {previousState} → {targetState}",
            Actor = "SENTINEL_ENGINE",
            CorrelationId = transaction.CorrelationId,
            EvidenceId = evidenceId,
            StateTransitionId = transition.Id,
            KoreId = transaction.KoreId,
            PreviousState = previousState,
            NewState = targetState,
            EventHash = ComputeEventHash(transition.Id, SentinelEventType.STATE_CHANGED, DateTime.UtcNow),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.SentinelEvents.Add(sentinelEvent);

        try
        {
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation(
                "Transition applied successfully: {TransitionId} for transaction {TransactionId}",
                transition.Id, transaction.Id);

            return new StateTransitionResult
            {
                TransitionOccurred = true,
                PreviousState = previousState,
                NewState = targetState,
                TransitionId = transition.Id,
                TriggerEvidenceId = evidenceId,
                Trigger = trigger,
                NewStateVersion = newStateVersion
            };
        }
        catch (DbUpdateConcurrencyException ex)
        {
            _logger.LogWarning(ex,
                "Concurrency conflict applying transition for transaction {TransactionId}",
                transaction.Id);

            return new StateTransitionResult
            {
                TransitionOccurred = false,
                PreviousState = previousState,
                ErrorMessage = "Concurrency conflict - transaction was modified by another process"
            };
        }
    }

    private string ComputeTransitionHash(TransactionStateTransition transition)
    {
        var data = $"{transition.Id}|{transition.TransactionId}|{transition.FromState}|{transition.ToState}|{transition.StateVersion}|{transition.TransitionedAt:O}|{transition.PreviousRecordHash ?? ""}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    private string ComputeEventHash(Guid transitionId, SentinelEventType eventType, DateTime occurredAt)
    {
        var data = $"{transitionId}|{eventType}|{occurredAt:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

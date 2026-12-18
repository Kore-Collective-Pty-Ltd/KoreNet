using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L2 - ORCHESTRATION &amp; STATE CONTROL
/// Manages the canonical state machine: INIT → RECEIVED → DOCUMENTED → RECOGNITION_CANDIDATE
/// Enforces valid transitions and records each state change with hash chain integrity.
/// </summary>
public interface IL2OrchestrationService
{
    Task<GbccPipelineResult> TransitionToReceivedAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> TransitionToDocumentedAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> TransitionToRecognitionCandidateAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> TransitionStateAsync(GbccTransaction transaction, TransactionState newState, string trigger, string evidence, CancellationToken ct = default);
    bool IsValidTransition(TransactionState from, TransactionState to);
}

public class L2OrchestrationService : IL2OrchestrationService
{
    private readonly ILogger<L2OrchestrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private static readonly Dictionary<TransactionState, TransactionState[]> ValidTransitions = new()
    {
        [TransactionState.INIT] = new[] { TransactionState.RECEIVED, TransactionState.FAILED },
        [TransactionState.RECEIVED] = new[] { TransactionState.DOCUMENTED, TransactionState.FAILED, TransactionState.REJECTED },
        [TransactionState.DOCUMENTED] = new[] { TransactionState.RECOGNITION_CANDIDATE, TransactionState.FAILED, TransactionState.REJECTED },
        [TransactionState.RECOGNITION_CANDIDATE] = new[] { TransactionState.RECOGNIZED, TransactionState.FLAGGED, TransactionState.FAILED },
        [TransactionState.RECOGNIZED] = new[] { TransactionState.BANK_PENDING, TransactionState.BANK_CONFIRMED, TransactionState.HOLD },
        [TransactionState.BANK_PENDING] = new[] { TransactionState.BANK_CONFIRMED, TransactionState.HOLD, TransactionState.FAILED },
        [TransactionState.BANK_CONFIRMED] = new[] { TransactionState.PROMOTED, TransactionState.HOLD },
        [TransactionState.FLAGGED] = new[] { TransactionState.RECOGNIZED, TransactionState.REJECTED, TransactionState.HOLD },
        [TransactionState.PROMOTED] = new[] { TransactionState.SETTLED },
        [TransactionState.HOLD] = new[] { TransactionState.RECOGNIZED, TransactionState.BANK_PENDING, TransactionState.REJECTED },
        [TransactionState.SETTLED] = Array.Empty<TransactionState>(),
        [TransactionState.REJECTED] = Array.Empty<TransactionState>(),
        [TransactionState.FAILED] = Array.Empty<TransactionState>()
    };

    public L2OrchestrationService(
        ILogger<L2OrchestrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public Task<GbccPipelineResult> TransitionToReceivedAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        return TransitionStateAsync(transaction, TransactionState.RECEIVED, "L2_ORCHESTRATION", "Signal received and validated", ct);
    }

    public Task<GbccPipelineResult> TransitionToDocumentedAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        return TransitionStateAsync(transaction, TransactionState.DOCUMENTED, "L2_ORCHESTRATION", "Transaction documented with all required fields", ct);
    }

    public Task<GbccPipelineResult> TransitionToRecognitionCandidateAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        return TransitionStateAsync(transaction, TransactionState.RECOGNITION_CANDIDATE, "L2_ORCHESTRATION", "Promoted to recognition candidate", ct);
    }

    public async Task<GbccPipelineResult> TransitionStateAsync(
        GbccTransaction transaction,
        TransactionState newState,
        string trigger,
        string evidence,
        CancellationToken ct = default)
    {
        var txId = transaction.TransactionId;
        var currentState = transaction.CurrentState;

        _logger.LogInformation("L2-ORCHESTRATION: Transitioning {TransactionId} from {From} to {To}",
            txId, currentState, newState);

        // Validate transition
        if (!IsValidTransition(currentState, newState))
        {
            _logger.LogWarning("L2-ORCHESTRATION: Invalid transition {From} → {To} for {TransactionId}",
                currentState, newState, txId);

            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = txId,
                CurrentState = currentState,
                Layer = "L2-ORCHESTRATION",
                ErrorCode = "INVALID_TRANSITION",
                ErrorMessage = $"Cannot transition from {currentState} to {newState}"
            };
        }

        // Get previous hash for chain integrity
        var previousHash = transaction.StateTransitions.LastOrDefault()?.TransitionHash ?? "";

        // Record transition
        var transition = new GbccStateTransition
        {
            TransitionId = GenerateId("ST"),
            TransactionId = txId,
            FromState = currentState,
            ToState = newState,
            Trigger = trigger,
            Evidence = evidence,
            PreviousTransitionHash = previousHash,
            TransitionedAt = DateTime.UtcNow,
            TransitionedBy = "L2-OrchestrationService"
        };
        transition.TransitionHash = ComputeHash(
            $"{transition.TransitionId}|{currentState}|{newState}|{previousHash}|{DateTime.UtcNow:O}");

        // Update transaction state
        transaction.PreviousState = currentState;
        transaction.CurrentState = newState;
        transaction.UpdatedAt = DateTime.UtcNow;
        transaction.StateTransitions.Add(transition);

        // Update state-specific timestamps
        UpdateStateTimestamp(transaction, newState);

        await _auditTrail.LogAsync("GBCC.L2.StateTransition", new
        {
            txId,
            fromState = currentState.ToString(),
            toState = newState.ToString(),
            trigger,
            transitionHash = transition.TransitionHash,
            timestamp = DateTime.UtcNow
        });

        _logger.LogInformation("L2-ORCHESTRATION: {TransactionId} transitioned {From} → {To} ✓",
            txId, currentState, newState);

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = txId,
            CurrentState = newState,
            Layer = "L2-ORCHESTRATION",
            Message = $"State transitioned from {currentState} to {newState}",
            Details = new Dictionary<string, string>
            {
                ["fromState"] = currentState.ToString(),
                ["toState"] = newState.ToString(),
                ["transitionHash"] = transition.TransitionHash
            }
        };
    }

    public bool IsValidTransition(TransactionState from, TransactionState to)
    {
        if (!ValidTransitions.TryGetValue(from, out var validTargets))
            return false;
        return validTargets.Contains(to);
    }

    private static void UpdateStateTimestamp(GbccTransaction transaction, TransactionState newState)
    {
        switch (newState)
        {
            case TransactionState.RECEIVED:
                transaction.ReceivedAt = DateTime.UtcNow;
                break;
            case TransactionState.DOCUMENTED:
                transaction.DocumentedAt = DateTime.UtcNow;
                break;
            case TransactionState.RECOGNITION_CANDIDATE:
                transaction.RecognitionCandidateAt = DateTime.UtcNow;
                break;
            case TransactionState.BANK_CONFIRMED:
                transaction.BankConfirmedAt = DateTime.UtcNow;
                break;
            case TransactionState.PROMOTED:
                transaction.PromotedAt = DateTime.UtcNow;
                break;
            case TransactionState.SETTLED:
                transaction.SettledAt = DateTime.UtcNow;
                break;
        }
    }

    private static string GenerateId(string prefix)
    {
        var bytes = RandomNumberGenerator.GetBytes(6);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(bytes).ToUpper()}";
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

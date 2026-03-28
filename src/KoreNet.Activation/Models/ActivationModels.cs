using System.Text.Json.Serialization;

namespace KoreNet.Activation.Models;

/// <summary>
/// Phase 2: Activation State Machine
/// Version: 7777.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// State transitions: GENESIS_LOCKED -> ACTIVATION_PENDING -> ACTIVE
/// Posting only allowed in ACTIVE state
/// All postings auditable with hash chaining
/// </summary>
public enum ActivationState
{
    GENESIS_LOCKED,
    ACTIVATION_PENDING,
    ACTIVE,
    SUSPENDED,
    DEACTIVATED
}

/// <summary>
/// Request to start activation (GENESIS_LOCKED -> ACTIVATION_PENDING)
/// </summary>
public class ActivationStartRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string InitiatedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool RequireHumanAck { get; set; } = true;
    public string? CorrelationId { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Request to complete activation (ACTIVATION_PENDING -> ACTIVE)
/// </summary>
public class ActivationCompleteRequest
{
    public string EpochId { get; set; } = string.Empty;
    public string CompletedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    public string? CorrelationId { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Response for activation operations
/// </summary>
public class ActivationResponse
{
    public bool Success { get; set; }
    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ActivationState PreviousState { get; set; }
    public ActivationState CurrentState { get; set; }
    public DateTime TransitionedAtUtc { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Activation status query response
/// </summary>
public class ActivationStatusResponse
{
    public string EpochId { get; set; } = string.Empty;
    public ActivationState CurrentState { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public DateTime LastTransitionAtUtc { get; set; }
    public string TransitionedBy { get; set; } = string.Empty;
    public bool PostingEnabled { get; set; }
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Activation history entry
/// </summary>
public class ActivationHistoryEntry
{
    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ActivationState FromState { get; set; }
    public ActivationState ToState { get; set; }
    public DateTime TransitionedAtUtc { get; set; }
    public string TransitionedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Valid state transitions map
/// </summary>
public static class ActivationStateTransitions
{
    private static readonly Dictionary<ActivationState, List<ActivationState>> ValidTransitions = new()
    {
        { ActivationState.GENESIS_LOCKED, new List<ActivationState> { ActivationState.ACTIVATION_PENDING } },
        { ActivationState.ACTIVATION_PENDING, new List<ActivationState> { ActivationState.ACTIVE, ActivationState.GENESIS_LOCKED } },
        { ActivationState.ACTIVE, new List<ActivationState> { ActivationState.SUSPENDED, ActivationState.DEACTIVATED } },
        { ActivationState.SUSPENDED, new List<ActivationState> { ActivationState.ACTIVE, ActivationState.DEACTIVATED } },
        { ActivationState.DEACTIVATED, new List<ActivationState>() }
    };

    public static bool IsValidTransition(ActivationState from, ActivationState to)
    {
        return ValidTransitions.TryGetValue(from, out var validTargets) && validTargets.Contains(to);
    }

    public static List<ActivationState> GetValidTargetStates(ActivationState from)
    {
        return ValidTransitions.TryGetValue(from, out var validTargets) ? validTargets : new List<ActivationState>();
    }
}

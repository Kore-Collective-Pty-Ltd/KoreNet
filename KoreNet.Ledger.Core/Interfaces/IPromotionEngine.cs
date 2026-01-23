using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Promotion Engine interface for the financial state machine.
/// Enforces: Event -> Recognized -> Legally Pending -> Promoted -> Settled -> Immutable
/// No bypass paths allowed.
/// </summary>
public interface IPromotionEngine
{
    /// <summary>
    /// Attempts to promote an entry to the next state.
    /// Returns the result of the promotion attempt.
    /// </summary>
    Task<PromotionResult> PromoteAsync(Guid entryId, string promotedBy, string? reason = null);
    
    /// <summary>
    /// Validates if an entry can be promoted to the next state.
    /// </summary>
    Task<PromotionValidationResult> ValidatePromotionAsync(Guid entryId);
    
    /// <summary>
    /// Gets the current promotion state of an entry.
    /// </summary>
    Task<PromotionState> GetPromotionStateAsync(Guid entryId);
    
    /// <summary>
    /// Gets the next valid promotion state for an entry.
    /// </summary>
    PromotionState? GetNextState(PromotionState currentState);
    
    /// <summary>
    /// Checks if a transition from one state to another is valid.
    /// </summary>
    bool IsValidTransition(PromotionState from, PromotionState to);
    
    /// <summary>
    /// Rejects a promotion, moving the entry to REJECTED state.
    /// </summary>
    Task<PromotionResult> RejectAsync(Guid entryId, string rejectedBy, string reason);
    
    /// <summary>
    /// Suspends an entry, moving it to SUSPENDED state.
    /// </summary>
    Task<PromotionResult> SuspendAsync(Guid entryId, string suspendedBy, string reason);
    
    /// <summary>
    /// Resumes a suspended entry, returning it to its previous state.
    /// </summary>
    Task<PromotionResult> ResumeAsync(Guid entryId, string resumedBy, string? reason = null);
    
    /// <summary>
    /// Requests manual review for an entry.
    /// </summary>
    Task<PromotionResult> RequestManualReviewAsync(Guid entryId, string requestedBy, string reason);
    
    /// <summary>
    /// Completes manual review and continues promotion.
    /// </summary>
    Task<PromotionResult> CompleteManualReviewAsync(Guid entryId, string reviewedBy, bool approved, string? comments = null);
    
    /// <summary>
    /// Gets the promotion history for an entry.
    /// </summary>
    Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId);
    
    /// <summary>
    /// Processes a batch of entries for promotion.
    /// </summary>
    Task<BatchPromotionResult> PromoteBatchAsync(List<Guid> entryIds, string promotedBy);
}

/// <summary>
/// Result of a promotion attempt.
/// </summary>
public class PromotionResult
{
    public bool Success { get; set; }
    public Guid EntryId { get; set; }
    public PromotionState PreviousState { get; set; }
    public PromotionState NewState { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
    public string? PromotedBy { get; set; }
    public List<string> Warnings { get; set; } = new();
    public string? AuditReference { get; set; }
}

/// <summary>
/// Result of promotion validation.
/// </summary>
public class PromotionValidationResult
{
    public bool CanPromote { get; set; }
    public Guid EntryId { get; set; }
    public PromotionState CurrentState { get; set; }
    public PromotionState? NextState { get; set; }
    public List<string> BlockingReasons { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
    public bool RequiresApproval { get; set; }
    public List<InstitutionalRole> RequiredApprovalRoles { get; set; } = new();
    public int PendingApprovals { get; set; }
    public int RequiredApprovals { get; set; }
}

/// <summary>
/// Entry in the promotion history.
/// </summary>
public class PromotionHistoryEntry
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntryId { get; set; }
    public PromotionState FromState { get; set; }
    public PromotionState ToState { get; set; }
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
    public string ActorId { get; set; } = string.Empty;
    public string ActorName { get; set; } = string.Empty;
    public string? Reason { get; set; }
    public string? Comments { get; set; }
    public string TransitionHash { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
}

/// <summary>
/// Result of batch promotion.
/// </summary>
public class BatchPromotionResult
{
    public int TotalCount { get; set; }
    public int SuccessCount { get; set; }
    public int FailureCount { get; set; }
    public List<PromotionResult> Results { get; set; } = new();
    public DateTime StartedAtUtc { get; set; }
    public DateTime CompletedAtUtc { get; set; }
    public TimeSpan Duration => CompletedAtUtc - StartedAtUtc;
}

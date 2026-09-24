namespace KoreNet.Ops.Domain.Models;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Exceptions;

public sealed class UvVisibilityRecord
{
    private static readonly Dictionary<UvVisibilityState, HashSet<UvVisibilityState>> AllowedTransitions = new()
    {
        [UvVisibilityState.NOT_VISIBLE] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.VISIBLE,
            UvVisibilityState.EXCEPTION
        },
        [UvVisibilityState.VISIBLE] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.DEPENDABLE,
            UvVisibilityState.EXCEPTION
        },
        [UvVisibilityState.DEPENDABLE] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.AVAILABLE,
            UvVisibilityState.EXCEPTION
        },
        [UvVisibilityState.AVAILABLE] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.SPENDABLE,
            UvVisibilityState.EXCEPTION
        },
        [UvVisibilityState.SPENDABLE] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.EXCEPTION
        },
        [UvVisibilityState.EXCEPTION] = new HashSet<UvVisibilityState>
        {
            UvVisibilityState.NOT_VISIBLE
        }
    };

    public required string KoreId { get; init; }
    public required string TransactionId { get; init; }
    public UvVisibilityState CurrentState { get; private set; } = UvVisibilityState.NOT_VISIBLE;
    public List<UvTransition> TransitionHistory { get; } = new();

    public void TransitionTo(UvVisibilityState target, PostingEvidence evidence)
    {
        if (!AllowedTransitions.TryGetValue(CurrentState, out var allowed) || !allowed.Contains(target))
        {
            throw new IllegalStateTransitionException(CurrentState, target);
        }

        if (evidence.Status == PostingStatus.FAILED)
        {
            throw new InsufficientEvidenceException(CurrentState, target, evidence.Reason);
        }

        var transition = new UvTransition
        {
            From = CurrentState,
            To = target,
            Timestamp = DateTimeOffset.UtcNow,
            EvidenceTransactionId = evidence.TransactionId,
            EvidenceStatus = evidence.Status
        };

        TransitionHistory.Add(transition);
        CurrentState = target;
    }

    public void ForceException(string reason)
    {
        var transition = new UvTransition
        {
            From = CurrentState,
            To = UvVisibilityState.EXCEPTION,
            Timestamp = DateTimeOffset.UtcNow,
            EvidenceTransactionId = string.Empty,
            EvidenceStatus = PostingStatus.FAILED,
            ExceptionReason = reason
        };

        TransitionHistory.Add(transition);
        CurrentState = UvVisibilityState.EXCEPTION;
    }
}

public sealed class UvTransition
{
    public required UvVisibilityState From { get; init; }
    public required UvVisibilityState To { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required string EvidenceTransactionId { get; init; }
    public required PostingStatus EvidenceStatus { get; init; }
    public string? ExceptionReason { get; init; }
}

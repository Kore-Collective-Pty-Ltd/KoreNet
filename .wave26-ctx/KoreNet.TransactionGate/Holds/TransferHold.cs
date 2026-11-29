namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// A hold placed on a Kore-originated transfer.
/// </summary>
public sealed class TransferHold
{
    /// <summary>Unique hold identifier.</summary>
    public string HoldId { get; set; } = string.Empty;

    /// <summary>Kore payment/transfer identifier this hold blocks.</summary>
    public string TransferId { get; set; } = string.Empty;

    /// <summary>Distributed tracing correlation identifier.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>Hold type per the hold-management policy.</summary>
    public TransferHoldType HoldType { get; set; }

    /// <summary>Lifecycle state.</summary>
    public TransferHoldState State { get; set; } = TransferHoldState.Active;

    /// <summary>Why the hold was placed.</summary>
    public string Reason { get; set; } = string.Empty;

    /// <summary>Who/what placed the hold.</summary>
    public string PlacedBy { get; set; } = string.Empty;

    /// <summary>When the hold was placed.</summary>
    public DateTimeOffset PlacedAtUtc { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>
    /// The designated account that was approved at approval time. Once set, the
    /// destination is locked — any change after approval invalidates the approval
    /// and stops the transfer (posting_rule).
    /// </summary>
    public string? ApprovedDesignatedAccountId { get; set; }

    /// <summary>Beneficial account holder captured at approval time; required to match on posting.</summary>
    public string? ApprovedBeneficialHolderId { get; set; }

    /// <summary>When the hold was cleared/released/stopped.</summary>
    public DateTimeOffset? ResolvedAtUtc { get; set; }

    /// <summary>Actor or component that resolved the hold ("AUTO" for policy auto-clear).</summary>
    public string? ResolvedBy { get; set; }

    /// <summary>Recorded resolution reason.</summary>
    public string? ResolutionReason { get; set; }

    /// <summary>Approval record id under which a protected hold was released.</summary>
    public string? ReleaseApprovalId { get; set; }

    /// <summary>When the hold was last revalidated.</summary>
    public DateTimeOffset? LastRevalidatedAtUtc { get; set; }

    /// <summary>Number of revalidations performed.</summary>
    public int RevalidationCount { get; set; }

    /// <summary>Unmet resume conditions recorded at the last revalidation.</summary>
    public List<string> LastUnmetConditions { get; set; } = new();
}

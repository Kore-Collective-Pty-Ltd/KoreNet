using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// PayLocksX payment lock — durable record of a time-locked / conditional
/// payment. The row is the source of truth for lock lifecycle state
/// (Active / Released / Refunded / Expired / ForceReleased / Settled);
/// multi-party approvals, disputes and the audit trail live in sibling
/// tables. No on-chain transaction hash is fabricated: TxHash stays null
/// until a real settlement rail reports one.
/// </summary>
[Table("PayLockXLocks")]
public class PayLockXLockEntity
{
    [Key][MaxLength(64)]
    public string LockId { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string OwnerAddress { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string BeneficiaryAddress { get; set; } = string.Empty;

    [Column(TypeName = "decimal(38,18)")]
    public decimal Amount { get; set; }

    [Required][MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [Required][MaxLength(32)]
    public string Chain { get; set; } = string.Empty;

    /// <summary>Active | Released | Refunded | Expired | ForceReleased | Settled</summary>
    [Required][MaxLength(32)]
    public string Status { get; set; } = "Active";

    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAtUtc { get; set; }
    public DateTime? ReleasedAtUtc { get; set; }
    public DateTime? SettledAtUtc { get; set; }

    /// <summary>Number of distinct approver signatures required before release.</summary>
    public int RequiredApprovals { get; set; } = 1;

    /// <summary>JSON array of the named approver addresses, when configured.</summary>
    [MaxLength(4000)]
    public string? RequiredApproversJson { get; set; }

    [MaxLength(2000)]
    public string? ReleaseCondition { get; set; }

    [MaxLength(500)]
    public string? Reference { get; set; }

    [MaxLength(128)]
    public string? CorrelationId { get; set; }

    /// <summary>PayBlockX escrow identifier this lock is coordinated with, when linked.</summary>
    [MaxLength(128)]
    public string? LinkedEscrowId { get; set; }

    /// <summary>Real settlement transaction hash reported by the rail — never fabricated.</summary>
    [MaxLength(256)]
    public string? TxHash { get; set; }

    /// <summary>LICK signature presented at creation, retained for audit evidence.</summary>
    [MaxLength(1024)]
    public string? CreationSignature { get; set; }
}

/// <summary>
/// One recorded approval signature per (LockId, ApproverAddress). The
/// signature was verified against the LICK HMAC/RS256 key service before
/// the row was written; re-submission by the same approver is idempotent
/// and cannot inflate the approval count.
/// </summary>
[Table("PayLockXApprovals")]
public class PayLockXApprovalEntity
{
    [Required][MaxLength(64)]
    public string LockId { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string ApproverAddress { get; set; } = string.Empty;

    [Required][MaxLength(1024)]
    public string Signature { get; set; } = string.Empty;

    public DateTime ApprovedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// PayLocksX dispute record. Status: Open | Resolved | Escalated.
/// At most one Open dispute per lock is enforced by the service layer.
/// </summary>
[Table("PayLockXDisputes")]
public class PayLockXDisputeEntity
{
    [Key][MaxLength(64)]
    public string DisputeId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string LockId { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string DisputantAddress { get; set; } = string.Empty;

    [Required][MaxLength(2000)]
    public string Reason { get; set; } = string.Empty;

    [Required]
    public string Evidence { get; set; } = string.Empty;

    /// <summary>Open | Resolved | Escalated</summary>
    [Required][MaxLength(32)]
    public string Status { get; set; } = "Open";

    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ResolvedAtUtc { get; set; }

    [MaxLength(2000)]
    public string? Resolution { get; set; }

    /// <summary>DisputeOutcome enum name applied at resolution.</summary>
    [MaxLength(64)]
    public string? Outcome { get; set; }

    [MaxLength(256)]
    public string? ArbiterAddress { get; set; }
}

/// <summary>
/// Append-only audit event for a lock lifecycle transition. Written inside
/// the same unit of work as the state change it describes.
/// </summary>
[Table("PayLockXAuditEvents")]
public class PayLockXAuditEventEntity
{
    [Key]
    public long Id { get; set; }

    [Required][MaxLength(64)]
    public string LockId { get; set; } = string.Empty;

    /// <summary>e.g. LockCreated, LockReleased, ApprovalRecorded, DisputeRaised, EscrowLinked, LockSettled</summary>
    [Required][MaxLength(64)]
    public string EventType { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string Actor { get; set; } = string.Empty;

    [Required]
    public string Description { get; set; } = string.Empty;

    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;

    [MaxLength(256)]
    public string? TxHash { get; set; }

    /// <summary>JSON object with event-specific detail (never secrets).</summary>
    public string? DetailsJson { get; set; }
}

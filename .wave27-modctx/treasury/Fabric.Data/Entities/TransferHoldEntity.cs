using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Persisted transfer hold per KORE-TRANSFER-HOLD-MANAGEMENT-V2.
    /// Holds live beside SettlementTransactions/Beneficiaries/VaultBalances in the
    /// settlement store so hold revalidation reads one consistent domain.
    /// </summary>
    [Table("TransferHolds")]
    public class TransferHoldEntity
    {
        [Key]
        public Guid Id { get; set; }

        /// <summary>Unique hold identifier (business key).</summary>
        [Required]
        [MaxLength(64)]
        public string HoldId { get; set; } = string.Empty;

        /// <summary>Kore payment/transfer identifier this hold blocks.</summary>
        [Required]
        [MaxLength(128)]
        public string TransferId { get; set; } = string.Empty;

        /// <summary>Distributed tracing correlation identifier.</summary>
        [MaxLength(64)]
        public string CorrelationId { get; set; } = string.Empty;

        /// <summary>Hold type name (TransferHoldType enum member).</summary>
        [Required]
        [MaxLength(64)]
        public string HoldType { get; set; } = string.Empty;

        /// <summary>Lifecycle state: Active | Cleared | Released | Stopped.</summary>
        [Required]
        [MaxLength(16)]
        public string State { get; set; } = "Active";

        /// <summary>Why the hold was placed.</summary>
        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        /// <summary>Actor or service that placed the hold.</summary>
        [MaxLength(128)]
        public string PlacedBy { get; set; } = string.Empty;

        public DateTimeOffset PlacedAtUtc { get; set; } = DateTimeOffset.UtcNow;

        /// <summary>Designated account locked at approval time.</summary>
        [MaxLength(128)]
        public string? ApprovedDesignatedAccountId { get; set; }

        /// <summary>Beneficial holder locked at approval time.</summary>
        [MaxLength(128)]
        public string? ApprovedBeneficialHolderId { get; set; }

        /// <summary>Expected authorized amount for reconciliation comparison.</summary>
        [Column(TypeName = "decimal(38,18)")]
        public decimal? AuthorizedAmount { get; set; }

        /// <summary>Expected currency for reconciliation comparison.</summary>
        [MaxLength(16)]
        public string? AuthorizedCurrency { get; set; }

        /// <summary>
        /// For protected holds: set by the ops/compliance workflow when the hold's
        /// cause is resolved. Combined with <see cref="ReleaseApprovalId"/> this
        /// gates protected-hold release (RESOLVE_CAUSE_AND_RECORD_REQUIRED_APPROVAL).
        /// </summary>
        public bool CauseResolved { get; set; }

        /// <summary>Recorded approval id under which a protected hold may be released.</summary>
        [MaxLength(128)]
        public string? ReleaseApprovalId { get; set; }

        /// <summary>Set when all approvals required for the transfer are complete.</summary>
        public bool ApprovalsComplete { get; set; }

        public DateTimeOffset? ResolvedAtUtc { get; set; }

        [MaxLength(128)]
        public string? ResolvedBy { get; set; }

        [MaxLength(1024)]
        public string? ResolutionReason { get; set; }

        public DateTimeOffset? LastRevalidatedAtUtc { get; set; }

        public int RevalidationCount { get; set; }

        /// <summary>JSON array of unmet resume conditions at the last revalidation.</summary>
        [MaxLength(2048)]
        public string? LastUnmetConditionsJson { get; set; }

        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}

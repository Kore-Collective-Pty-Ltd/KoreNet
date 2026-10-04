using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Durable CRM store for KoreCRM.Module. Replaces the in-process
    /// ConcurrentDictionary stores in KoreCRMService — contacts, interactions,
    /// notes, relationships, beneficiary links and the CRM audit trail all
    /// survive pod restart in korenet_fabric.
    /// </summary>
    [Table("CrmContacts")]
    public class CrmContactEntity
    {
        [Key]
        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [StringLength(32)]
        public string ContactType { get; set; } = "INDIVIDUAL";

        [StringLength(32)]
        public string Status { get; set; } = "ACTIVE";

        [Required]
        [StringLength(500)]
        public string FullName { get; set; } = string.Empty;

        [StringLength(500)]
        public string OrganizationName { get; set; } = string.Empty;

        [StringLength(320)]
        public string Email { get; set; } = string.Empty;

        [StringLength(64)]
        public string Phone { get; set; } = string.Empty;

        [StringLength(64)]
        public string Mobile { get; set; } = string.Empty;

        [StringLength(8)]
        public string Country { get; set; } = "ZA";

        [StringLength(11)]
        public string PrimaryBic { get; set; } = string.Empty;

        [StringLength(64)]
        public string PrimaryAccount { get; set; } = string.Empty;

        [StringLength(500)]
        public string PrimaryBankName { get; set; } = string.Empty;

        [StringLength(32)]
        public string PrimaryBranchCode { get; set; } = string.Empty;

        [StringLength(3)]
        public string PrimaryCurrency { get; set; } = "ZAR";

        [StringLength(32)]
        public string KycStatus { get; set; } = "NOT_STARTED";

        public DateTime? KycVerifiedAtUtc { get; set; }

        [StringLength(32)]
        public string RiskRating { get; set; } = "UNRATED";

        [StringLength(32)]
        public string SanctionsStatus { get; set; } = "CLEAR";

        [StringLength(32)]
        public string PepStatus { get; set; } = "NOT_CHECKED";

        [StringLength(64)]
        public string Segment { get; set; } = string.Empty;

        [StringLength(32)]
        public string Tier { get; set; } = string.Empty;

        /// <summary>text[] — tag list carried verbatim from the DTO.</summary>
        public List<string> Tags { get; set; } = new();

        [StringLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [StringLength(256)]
        public string AssignedTo { get; set; } = string.Empty;

        public int TotalPayments { get; set; }

        [Column(TypeName = "decimal(38,18)")]
        public decimal TotalPaymentValueZar { get; set; }

        public int TotalSettlements { get; set; }

        public int InteractionCount { get; set; }

        public DateTime? LastInteractionAtUtc { get; set; }

        public DateTime CreatedAtUtc { get; set; }

        public DateTime? UpdatedAtUtc { get; set; }

        [StringLength(256)]
        public string CreatedBy { get; set; } = "system";

        [StringLength(128)]
        public string LickSignature { get; set; } = string.Empty;
    }

    [Table("CrmInteractions")]
    public class CrmInteractionEntity
    {
        [Key]
        [StringLength(64)]
        public string InteractionId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [StringLength(32)]
        public string InteractionType { get; set; } = "NOTE";

        [StringLength(500)]
        public string Subject { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        [StringLength(500)]
        public string Outcome { get; set; } = string.Empty;

        [StringLength(256)]
        public string PerformedBy { get; set; } = "system";

        [StringLength(256)]
        public string ReferenceId { get; set; } = string.Empty;

        [StringLength(64)]
        public string ReferenceType { get; set; } = string.Empty;

        public DateTime CreatedAtUtc { get; set; }
    }

    [Table("CrmNotes")]
    public class CrmNoteEntity
    {
        [Key]
        [StringLength(64)]
        public string NoteId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [StringLength(500)]
        public string Title { get; set; } = string.Empty;

        public string Body { get; set; } = string.Empty;

        [StringLength(256)]
        public string Author { get; set; } = "system";

        public bool Pinned { get; set; }

        public DateTime CreatedAtUtc { get; set; }
    }

    [Table("CrmRelationships")]
    public class CrmRelationshipEntity
    {
        [Key]
        [StringLength(64)]
        public string RelationshipId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string SourceContactId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string TargetContactId { get; set; } = string.Empty;

        [StringLength(64)]
        public string RelationshipType { get; set; } = "PARTNER";

        public string Description { get; set; } = string.Empty;

        /// <summary>Free-form date strings carried verbatim (may be partial).</summary>
        [StringLength(64)]
        public string EffectiveFrom { get; set; } = string.Empty;

        [StringLength(64)]
        public string EffectiveTo { get; set; } = string.Empty;

        public DateTime CreatedAtUtc { get; set; }
    }

    [Table("CrmBeneficiaryLinks")]
    public class CrmBeneficiaryLinkEntity
    {
        [Key]
        [StringLength(64)]
        public string LinkId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string BeneficiaryId { get; set; } = string.Empty;

        public bool IsPrimary { get; set; }

        public DateTime LinkedAtUtc { get; set; }
    }

    /// <summary>
    /// CRM dead-letter queue. Rejected or blocked cross-integration events are
    /// stored durably for replay/purge — not silently dropped.
    /// </summary>
    [Table("CrmDlqEntries")]
    public class CrmDlqEntryEntity
    {
        [Key]
        [StringLength(64)]
        public string DlqId { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string Source { get; set; } = string.Empty;

        [StringLength(128)]
        public string EventType { get; set; } = string.Empty;

        public string ErrorMessage { get; set; } = string.Empty;

        public string PayloadJson { get; set; } = string.Empty;

        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [StringLength(64)]
        public string RelatedEntityId { get; set; } = string.Empty;

        /// <summary>ACTIVE | REPLAYED | PURGED</summary>
        [StringLength(32)]
        public string Status { get; set; } = "ACTIVE";

        public DateTime CreatedAtUtc { get; set; }

        public DateTime? ResolvedAtUtc { get; set; }

        [StringLength(1024)]
        public string ReplayNote { get; set; } = string.Empty;
    }

    /// <summary>
    /// Four-eyes approval gate. An approval stays PENDING until distinct
    /// approvers satisfy RequiredApprovals (→ APPROVED) or one REJECTs.
    /// </summary>
    [Table("CrmApprovals")]
    public class CrmApprovalEntity
    {
        [Key]
        [StringLength(64)]
        public string ApprovalId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string ContactId { get; set; } = string.Empty;

        [StringLength(64)]
        public string ApprovalType { get; set; } = string.Empty;

        [StringLength(500)]
        public string Title { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        /// <summary>PENDING | APPROVED | REJECTED | EXPIRED</summary>
        [StringLength(32)]
        public string Status { get; set; } = "PENDING";

        [Column(TypeName = "decimal(38,18)")]
        public decimal Amount { get; set; }

        [StringLength(3)]
        public string Currency { get; set; } = "ZAR";

        [StringLength(256)]
        public string RequestedBy { get; set; } = "system";

        public int RequiredApprovals { get; set; } = 1;

        /// <summary>text[] — distinct approver ids collected so far.</summary>
        public List<string> Approvers { get; set; } = new();

        /// <summary>text[] — approver whitelist; empty means any.</summary>
        public List<string> EligibleApprovers { get; set; } = new();

        [StringLength(64)]
        public string RelatedEntityId { get; set; } = string.Empty;

        [StringLength(64)]
        public string RelatedEntityType { get; set; } = string.Empty;

        public DateTime CreatedAtUtc { get; set; }

        /// <summary>Free-form expiry carried from the requester.</summary>
        [StringLength(64)]
        public string ExpiresAt { get; set; } = string.Empty;

        public DateTime? ResolvedAtUtc { get; set; }

        [StringLength(1024)]
        public string ResolutionNote { get; set; } = string.Empty;
    }

    /// <summary>
    /// CRM audit trail — the in-memory _auditTrail list made durable. Every
    /// mutation writes an entry inside the same transaction as the change.
    /// </summary>
    [Table("CrmAuditEntries")]
    public class CrmAuditEntryEntity
    {
        [Key]
        [StringLength(64)]
        public string AuditId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [StringLength(64)]
        public string Action { get; set; } = string.Empty;

        [StringLength(256)]
        public string Actor { get; set; } = "system";

        [StringLength(64)]
        public string TenantId { get; set; } = string.Empty;

        public DateTime OccurredAtUtc { get; set; }
    }
}

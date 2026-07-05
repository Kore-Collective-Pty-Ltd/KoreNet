using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for approval audit hashes.
    /// Provides immutable hash chain for approval audit trail.
    /// Per Section D of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("approval_audit_hash", Schema = "ops")]
    public class ApprovalAuditHashEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("approval_request_id")]
        public Guid ApprovalRequestId { get; set; }

        [Column("approval_step_id")]
        public Guid? ApprovalStepId { get; set; }

        [Required]
        [Column("sequence_number")]
        public int SequenceNumber { get; set; }

        [Required]
        [Column("action_type")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        [Required]
        [Column("action_timestamp")]
        public DateTime ActionTimestamp { get; set; }

        [Column("actor_user_id")]
        [MaxLength(100)]
        public string? ActorUserId { get; set; }

        [Column("actor_user_name")]
        [MaxLength(255)]
        public string? ActorUserName { get; set; }

        [Column("actor_role")]
        [MaxLength(100)]
        public string? ActorRole { get; set; }

        [Required]
        [Column("data_hash")]
        [MaxLength(128)]
        public string DataHash { get; set; } = string.Empty;

        [Required]
        [Column("previous_hash")]
        [MaxLength(128)]
        public string PreviousHash { get; set; } = string.Empty;

        [Required]
        [Column("chain_hash")]
        [MaxLength(128)]
        public string ChainHash { get; set; } = string.Empty;

        [Column("data_snapshot_json")]
        public string? DataSnapshotJson { get; set; }

        [Column("signature")]
        [MaxLength(512)]
        public string? Signature { get; set; }

        [Column("signature_algorithm")]
        [MaxLength(50)]
        public string? SignatureAlgorithm { get; set; }

        [Column("certificate_thumbprint")]
        [MaxLength(128)]
        public string? CertificateThumbprint { get; set; }

        [Column("blockchain_anchor_tx")]
        [MaxLength(128)]
        public string? BlockchainAnchorTx { get; set; }

        [Column("blockchain_anchor_at")]
        public DateTime? BlockchainAnchorAt { get; set; }

        [Column("verified")]
        public bool Verified { get; set; } = false;

        [Column("verified_at")]
        public DateTime? VerifiedAt { get; set; }

        [Column("verification_result")]
        [MaxLength(50)]
        public string? VerificationResult { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey("ApprovalRequestId")]
        public virtual ApprovalRequestEntity? ApprovalRequest { get; set; }

        [ForeignKey("ApprovalStepId")]
        public virtual ApprovalStepEntity? ApprovalStep { get; set; }
    }

    /// <summary>
    /// Audit hash action types.
    /// </summary>
    public static class AuditHashActionTypes
    {
        public const string REQUEST_CREATED = "REQUEST_CREATED";
        public const string STEP_APPROVED = "STEP_APPROVED";
        public const string STEP_REJECTED = "STEP_REJECTED";
        public const string STEP_SKIPPED = "STEP_SKIPPED";
        public const string STEP_ESCALATED = "STEP_ESCALATED";
        public const string REQUEST_COMPLETED = "REQUEST_COMPLETED";
        public const string REQUEST_EXPIRED = "REQUEST_EXPIRED";
        public const string REQUEST_CANCELLED = "REQUEST_CANCELLED";
    }
}

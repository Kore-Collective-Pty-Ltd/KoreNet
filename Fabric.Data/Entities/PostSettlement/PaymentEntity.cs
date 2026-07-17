using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Core payment entity for post-settlement control.
    /// Tracks payment state, visibility, and freeze status.
    /// </summary>
    [Table("payment", Schema = "settlement")]
    [Index(nameof(KoreId), IsUnique = true)]
    [Index(nameof(UETR))]
    [Index(nameof(FedwireRef))]
    [Index(nameof(CurrentState))]
    [Index(nameof(IsFrozen))]
    [Index(nameof(CreatedAt))]
    public class PaymentEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>External KoreNet identifier (unique)</summary>
        [Required]
        [Column("kore_id")]
        public Guid KoreId { get; set; }

        /// <summary>Payment rail type</summary>
        [Required]
        [Column("rail")]
        [MaxLength(20)]
        public string Rail { get; set; } = "SWIFT";

        /// <summary>Payment amount</summary>
        [Required]
        [Column("amount")]
        [Precision(20, 2)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Current payment state</summary>
        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "INITIATED";

        /// <summary>Customer visibility state</summary>
        [Required]
        [Column("visibility_state")]
        [MaxLength(30)]
        public string VisibilityState { get; set; } = "UNKNOWN";

        /// <summary>Whether the payment is frozen (no rerun allowed)</summary>
        [Required]
        [Column("is_frozen")]
        public bool IsFrozen { get; set; } = false;

        /// <summary>Timestamp when payment was frozen</summary>
        [Column("frozen_at")]
        public DateTime? FrozenAt { get; set; }

        /// <summary>Reason for freezing the payment</summary>
        [Column("freeze_reason")]
        [MaxLength(500)]
        public string? FreezeReason { get; set; }

        /// <summary>Sending instruction reference (immutable once sent)</summary>
        [Column("instruction_id")]
        [MaxLength(100)]
        public string? InstructionId { get; set; }

        /// <summary>End-to-end identifier</summary>
        [Column("end_to_end_id")]
        [MaxLength(100)]
        public string? EndToEndId { get; set; }

        /// <summary>SWIFT/ISO 20022 Unique End-to-end Transaction Reference</summary>
        [Column("uetr")]
        public Guid? UETR { get; set; }

        /// <summary>Fedwire reference number</summary>
        [Column("fedwire_ref")]
        [MaxLength(50)]
        public string? FedwireRef { get; set; }

        /// <summary>Sender institution identifier</summary>
        [Column("sender_institution")]
        [MaxLength(255)]
        public string? SenderInstitution { get; set; }

        /// <summary>Receiver institution identifier</summary>
        [Column("receiver_institution")]
        [MaxLength(255)]
        public string? ReceiverInstitution { get; set; }

        /// <summary>Sender account reference (tokenized/hashed)</summary>
        [Column("sender_account_ref")]
        [MaxLength(255)]
        public string? SenderAccountRef { get; set; }

        /// <summary>Receiver account reference (tokenized/hashed)</summary>
        [Column("receiver_account_ref")]
        [MaxLength(255)]
        public string? ReceiverAccountRef { get; set; }

        /// <summary>Source vault ID</summary>
        [Column("source_vault_id")]
        [MaxLength(100)]
        public string? SourceVaultId { get; set; }

        /// <summary>Target vault ID</summary>
        [Column("target_vault_id")]
        [MaxLength(100)]
        public string? TargetVaultId { get; set; }

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Beneficiary account (masked)</summary>
        [Column("beneficiary_account")]
        [MaxLength(100)]
        public string? BeneficiaryAccount { get; set; }

        /// <summary>Payment description/remittance info</summary>
        [Column("description")]
        [MaxLength(500)]
        public string? Description { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}

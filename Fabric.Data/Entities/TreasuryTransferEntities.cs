using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for treasury transfer records.
    /// Stores the canonical transfer instruction and execution state.
    /// </summary>
    [Table("TreasuryTransferInstructions")]
    public class TreasuryTransferInstructionEntity
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string IssuingBankName { get; set; } = string.Empty;

        [Required]
        [StringLength(10)]
        public string IssuingBankCountry { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string IssuingBankTreasuryAccountRef { get; set; } = string.Empty;

        [StringLength(20)]
        public string? IssuingBankBic { get; set; }

        [Required]
        [StringLength(20)]
        public string DeterminedRail { get; set; } = "AUTO";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        public DateTime ValueDate { get; set; }

        [Required]
        [StringLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string BeneficiaryBankName { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string BeneficiaryAccountType { get; set; } = "Current";

        [Required]
        [StringLength(100)]
        public string BeneficiaryAccountNumberOrIban { get; set; } = string.Empty;

        [StringLength(50)]
        public string? BeneficiaryBranchCode { get; set; }

        [StringLength(100)]
        public string? BeneficiaryBranchName { get; set; }

        [StringLength(20)]
        public string? BeneficiaryBankBicSwift { get; set; }

        [StringLength(10)]
        public string? BeneficiaryCountry { get; set; }

        [StringLength(500)]
        public string? BeneficiaryAddress { get; set; }

        [Required]
        [StringLength(500)]
        public string ReferenceLine { get; set; } = string.Empty;

        public bool RequireAccountConfirmation { get; set; } = true;
        public bool RequireNameMatch { get; set; } = true;
        public bool AllowPartial { get; set; } = false;
        public int MaxRetries { get; set; } = 3;

        public int RequiredApprovers { get; set; } = 2;
        public string? ApproverIds { get; set; }

        [Required]
        [StringLength(200)]
        public string PurposeOfPayment { get; set; } = string.Empty;

        [StringLength(100)]
        public string? InvoiceOrCaseId { get; set; }

        [StringLength(100)]
        public string? KycReference { get; set; }

        public bool AmlScreeningRequired { get; set; } = true;

        [Required]
        [StringLength(30)]
        public string ExecutionProfile { get; set; } = "STANDARD";

        [StringLength(100)]
        public string? RequestedBy { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "PENDING";

        [StringLength(50)]
        public string? UETR { get; set; }

        [StringLength(100)]
        public string? KoreId { get; set; }

        [StringLength(100)]
        public string? BankReference { get; set; }

        [StringLength(100)]
        public string? JournalId { get; set; }

        public string? Metadata { get; set; }

        public DateTime? CompletedAt { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        [StringLength(50)]
        public string? ErrorCode { get; set; }
    }

    /// <summary>
    /// Entity for treasury transfer events.
    /// Stores the event timeline for each transfer.
    /// </summary>
    [Table("TreasuryTransferEvents")]
    public class TreasuryTransferEventEntity
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [StringLength(50)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [StringLength(20)]
        public string Step { get; set; } = string.Empty;

        [Required]
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public bool Success { get; set; }

        [StringLength(1000)]
        public string? Message { get; set; }

        [StringLength(50)]
        public string? ErrorCode { get; set; }

        public string? Details { get; set; }

        [StringLength(128)]
        public string? PayloadHash { get; set; }
    }

    /// <summary>
    /// Entity for treasury transfer audit artifacts.
    /// Stores immutable audit records with hash chain for tamper evidence.
    /// </summary>
    [Table("TreasuryTransferAuditArtifacts")]
    public class TreasuryTransferAuditArtifactEntity
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [StringLength(100)]
        public string ArtifactId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string ArtifactType { get; set; } = string.Empty;

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Required]
        [StringLength(128)]
        public string ContentHash { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string PreviousHash { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string ChainHash { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string SignedBy { get; set; } = string.Empty;

        [Required]
        [StringLength(256)]
        public string Signature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Entity for treasury transfer visibility snapshots.
    /// Stores pre/post execution visibility state from OmniVision/UV.
    /// </summary>
    [Table("TreasuryTransferVisibilitySnapshots")]
    public class TreasuryTransferVisibilitySnapshotEntity
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [StringLength(100)]
        public string SnapshotId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(10)]
        public string SnapshotType { get; set; } = string.Empty; // PRE or POST

        [Required]
        public DateTime CapturedAt { get; set; } = DateTime.UtcNow;

        [Column(TypeName = "decimal(38,2)")]
        public decimal SourceBalance { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal SourceAvailable { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal SourcePending { get; set; }

        [StringLength(50)]
        public string? SourceApoState { get; set; }

        [StringLength(50)]
        public string? LickStatus { get; set; }

        public string? OmniVisionData { get; set; }

        public string? UVData { get; set; }

        [Required]
        [StringLength(128)]
        public string SnapshotHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Entity for bank ops notes generated for manual execution fallback.
    /// </summary>
    [Table("TreasuryTransferOpsNotes")]
    public class TreasuryTransferOpsNoteEntity
    {
        [Key]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [StringLength(50)]
        public string NoteId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        [Required]
        [StringLength(200)]
        public string IssuingBank { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string TreasuryAccountRef { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string BeneficiaryBank { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [StringLength(20)]
        public string? BeneficiaryBic { get; set; }

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        public DateTime ValueDate { get; set; }

        [Required]
        [StringLength(500)]
        public string ReferenceLine { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string PurposeOfPayment { get; set; } = string.Empty;

        [Required]
        [StringLength(20)]
        public string RecommendedRail { get; set; } = string.Empty;

        public string? Instructions { get; set; }

        public string? RequiredApprovals { get; set; }

        public string? ComplianceChecks { get; set; }

        public string? MT103Template { get; set; }

        public string? PACS008Template { get; set; }

        [Required]
        [StringLength(100)]
        public string GeneratedBy { get; set; } = "KoreCollective.TreasuryTransfer.Orchestrator";

        [StringLength(50)]
        public string? ExecutionStatus { get; set; }

        public DateTime? ExecutedAt { get; set; }

        [StringLength(100)]
        public string? ExecutedBy { get; set; }

        [StringLength(100)]
        public string? ExecutionBankReference { get; set; }
    }
}

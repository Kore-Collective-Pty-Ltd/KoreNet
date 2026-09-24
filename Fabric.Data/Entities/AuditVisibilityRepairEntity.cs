using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for tracking all visibility repair operations.
    /// Provides immutable audit trail for compliance and regulatory requirements.
    /// All changes are logged with timestamps, operator, and details per constraint requirements.
    /// </summary>
    [Table("audit_visibility_repairs")]
    public class AuditVisibilityRepairEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("repair_job_id")]
        [MaxLength(100)]
        public string RepairJobId { get; set; } = string.Empty;

        [Required]
        [Column("operation_type")]
        [MaxLength(50)]
        public string OperationType { get; set; } = string.Empty;

        [Required]
        [Column("target_entity_type")]
        [MaxLength(50)]
        public string TargetEntityType { get; set; } = string.Empty;

        [Required]
        [Column("target_entity_id")]
        [MaxLength(100)]
        public string TargetEntityId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("beneficiary_id")]
        [MaxLength(100)]
        public string? BeneficiaryId { get; set; }

        [Column("bank_code")]
        [MaxLength(20)]
        public string? BankCode { get; set; }

        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        [Required]
        [Column("previous_state")]
        [MaxLength(50)]
        public string PreviousState { get; set; } = string.Empty;

        [Required]
        [Column("new_state")]
        [MaxLength(50)]
        public string NewState { get; set; } = string.Empty;

        [Column("previous_visibility_status")]
        [MaxLength(50)]
        public string? PreviousVisibilityStatus { get; set; }

        [Column("new_visibility_status")]
        [MaxLength(50)]
        public string? NewVisibilityStatus { get; set; }

        [Column("amount", TypeName = "decimal(18,2)")]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [Column("repair_action")]
        [MaxLength(100)]
        public string RepairAction { get; set; } = string.Empty;

        [Column("repair_details")]
        public string? RepairDetails { get; set; }

        [Column("sql_executed")]
        public string? SqlExecuted { get; set; }

        [Column("affected_rows")]
        public int AffectedRows { get; set; }

        [Required]
        [Column("operator_id")]
        [MaxLength(100)]
        public string OperatorId { get; set; } = string.Empty;

        [Column("operator_name")]
        [MaxLength(255)]
        public string? OperatorName { get; set; }

        [Column("operator_role")]
        [MaxLength(100)]
        public string? OperatorRole { get; set; }

        [Required]
        [Column("is_idempotent")]
        public bool IsIdempotent { get; set; }

        [Column("idempotency_key")]
        [MaxLength(100)]
        public string? IdempotencyKey { get; set; }

        [Column("was_already_repaired")]
        public bool WasAlreadyRepaired { get; set; }

        [Required]
        [Column("success")]
        public bool Success { get; set; }

        [Column("error_message")]
        [MaxLength(1000)]
        public string? ErrorMessage { get; set; }

        [Column("kore_chain_anchor_hash")]
        [MaxLength(66)]
        public string? KoreChainAnchorHash { get; set; }

        [Column("kore_chain_block_number")]
        [MaxLength(20)]
        public string? KoreChainBlockNumber { get; set; }

        [Column("ull_broadcast_id")]
        [MaxLength(100)]
        public string? UllBroadcastId { get; set; }

        [Column("sentinel_trigger_id")]
        [MaxLength(100)]
        public string? SentinelTriggerId { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Represents a transaction that has been credited but is not visible in reporting layers.
    /// Used by the Universal Visibility Repair Engine to detect and repair invisible credits.
    /// </summary>
    public class InvisibleCreditRecord
    {
        public Guid TransactionId { get; set; }
        public string? PaymentId { get; set; }
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? BeneficiaryId { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BankCode { get; set; }
        public string? BankName { get; set; }
        public string? AccountNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string CurrentStatus { get; set; } = string.Empty;
        public string? VisibilityStatus { get; set; }
        public bool GlPosted { get; set; }
        public bool IsSpendable { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? PostedAt { get; set; }
        public string? LastError { get; set; }
        public string DetectionReason { get; set; } = string.Empty;
        public string SuggestedRepairAction { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result of a visibility repair operation.
    /// </summary>
    public class VisibilityRepairResult
    {
        public string RepairJobId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalTransactionsScanned { get; set; }
        public int InvisibleCreditsDetected { get; set; }
        public int CreditsRepaired { get; set; }
        public int CreditsAlreadyVisible { get; set; }
        public int RepairsFailed { get; set; }
        public List<InvisibleCreditRecord> DetectedCredits { get; set; } = new();
        public List<AuditVisibilityRepairEntity> AuditRecords { get; set; } = new();
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }
}

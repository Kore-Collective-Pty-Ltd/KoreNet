using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for logging all ledger re-anchor operations.
    /// Provides immutable audit trail for compliance and regulatory requirements.
    /// Part of the KoreLedger Re-Anchor Procedure.
    /// </summary>
    [Table("audit_ledger_reanchor")]
    public class AuditLedgerReAnchorEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("reanchor_job_id")]
        [MaxLength(100)]
        public string ReanchorJobId { get; set; } = string.Empty;

        [Required]
        [Column("operation_type")]
        [MaxLength(50)]
        public string OperationType { get; set; } = string.Empty;

        [Required]
        [Column("source_table")]
        [MaxLength(100)]
        public string SourceTable { get; set; } = string.Empty;

        [Required]
        [Column("source_record_id")]
        [MaxLength(100)]
        public string SourceRecordId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("ledger_account_id")]
        [MaxLength(100)]
        public string? LedgerAccountId { get; set; }

        [Column("beneficiary_id")]
        [MaxLength(100)]
        public string? BeneficiaryId { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("mt103_reference")]
        [MaxLength(100)]
        public string? Mt103Reference { get; set; }

        [Column("iso20022_msg_id")]
        [MaxLength(100)]
        public string? Iso20022MsgId { get; set; }

        [Column("amount", TypeName = "decimal(18,2)")]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [Column("anomaly_type")]
        [MaxLength(100)]
        public string AnomalyType { get; set; } = string.Empty;

        [Column("anomaly_description")]
        [MaxLength(1000)]
        public string? AnomalyDescription { get; set; }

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

        [Column("previous_kore_id")]
        [MaxLength(34)]
        public string? PreviousKoreId { get; set; }

        [Column("new_kore_id")]
        [MaxLength(34)]
        public string? NewKoreId { get; set; }

        [Column("previous_vault_id")]
        [MaxLength(100)]
        public string? PreviousVaultId { get; set; }

        [Column("new_vault_id")]
        [MaxLength(100)]
        public string? NewVaultId { get; set; }

        [Column("previous_beneficiary_id")]
        [MaxLength(100)]
        public string? PreviousBeneficiaryId { get; set; }

        [Column("new_beneficiary_id")]
        [MaxLength(100)]
        public string? NewBeneficiaryId { get; set; }

        [Required]
        [Column("operator_id")]
        [MaxLength(100)]
        public string OperatorId { get; set; } = string.Empty;

        [Column("operator_name")]
        [MaxLength(255)]
        public string? OperatorName { get; set; }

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

        [Column("ull_broadcast_id")]
        [MaxLength(100)]
        public string? UllBroadcastId { get; set; }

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
}

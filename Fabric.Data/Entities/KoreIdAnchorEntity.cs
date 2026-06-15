using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for anchoring transactions to KoreIDs, VaultIds, LedgerAccounts, and Beneficiaries.
    /// Part of the KoreLedger Re-Anchor system for ensuring transaction integrity.
    /// </summary>
    [Table("kore_id_anchors")]
    public class KoreIdAnchorEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("kore_id")]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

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

        [Column("pacs008_msg_id")]
        [MaxLength(100)]
        public string? Pacs008MsgId { get; set; }

        [Column("payment_id")]
        [MaxLength(100)]
        public string? PaymentId { get; set; }

        [Column("settlement_reference")]
        [MaxLength(100)]
        public string? SettlementReference { get; set; }

        [Required]
        [Column("anchor_type")]
        [MaxLength(50)]
        public string AnchorType { get; set; } = string.Empty;

        [Required]
        [Column("anchor_status")]
        [MaxLength(50)]
        public string AnchorStatus { get; set; } = "ACTIVE";

        [Column("amount", TypeName = "decimal(18,2)")]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Column("source_system")]
        [MaxLength(100)]
        public string? SourceSystem { get; set; }

        [Column("source_transaction_id")]
        [MaxLength(100)]
        public string? SourceTransactionId { get; set; }

        [Column("is_reanchored")]
        public bool IsReanchored { get; set; }

        [Column("reanchor_job_id")]
        [MaxLength(100)]
        public string? ReanchorJobId { get; set; }

        [Column("reanchored_at")]
        public DateTime? ReanchoredAt { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}

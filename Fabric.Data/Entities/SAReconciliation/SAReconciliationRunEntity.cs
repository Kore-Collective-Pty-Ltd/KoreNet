using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.SAReconciliation
{
    [Table("sa_reconciliation_runs", Schema = "reconciliation")]
    [Index(nameof(DirectiveId), IsUnique = true)]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    public class SAReconciliationRunEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("directive_id")]
        [MaxLength(100)]
        public string DirectiveId { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "PENDING";

        [Column("correlation_id")]
        [MaxLength(100)]
        public string? CorrelationId { get; set; }

        [Required]
        [Column("requested_by")]
        [MaxLength(200)]
        public string RequestedBy { get; set; } = string.Empty;

        [Column("extraction_id")]
        [MaxLength(100)]
        public string? ExtractionId { get; set; }

        [Column("reconciliation_id")]
        [MaxLength(100)]
        public string? ReconciliationId { get; set; }

        [Column("enforcement_id")]
        [MaxLength(100)]
        public string? EnforcementId { get; set; }

        [Column("clarification_id")]
        [MaxLength(100)]
        public string? ClarificationId { get; set; }

        [Column("evidence_pack_id")]
        [MaxLength(100)]
        public string? EvidencePackId { get; set; }

        [Column("total_transactions")]
        public int TotalTransactions { get; set; }

        [Column("total_reconciled")]
        public int TotalReconciled { get; set; }

        [Column("total_enforced")]
        public int TotalEnforced { get; set; }

        [Column("total_compliance_held")]
        public int TotalComplianceHeld { get; set; }

        [Column("total_spendable")]
        public int TotalSpendable { get; set; }

        [Column("all_phases_succeeded")]
        public bool AllPhasesSucceeded { get; set; }

        [Column("evidence_hash")]
        [MaxLength(128)]
        public string? EvidenceHash { get; set; }

        [Column("lick_signature")]
        [MaxLength(256)]
        public string? LickSignature { get; set; }

        [Column("result_json", TypeName = "jsonb")]
        public string? ResultJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }
    }
}

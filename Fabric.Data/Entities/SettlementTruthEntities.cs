using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// EF Core entities for SettlementTruth service state persistence.
    /// Version 7.7.7 - No in-memory state.
    /// </summary>

    // ─────────────────────────────────────────────────────────────────────────
    // TreasuryBypassService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("TreasuryBypassRequests")]
    public class TreasuryBypassRequestEntity
    {
        [Key]
        [StringLength(50)]
        public string RequestId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(50)]
        public string BankCode { get; set; } = string.Empty;

        [StringLength(200)]
        public string SourceVaultId { get; set; } = string.Empty;

        [StringLength(200)]
        public string DestinationVaultId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(500)]
        public string Reason { get; set; } = string.Empty;

        /// <summary>TreasuryBypassMode enum stored as int.</summary>
        public int Mode { get; set; }

        public DateTime RequestedAt { get; set; }

        [StringLength(200)]
        public string RequestedBy { get; set; } = string.Empty;

        [StringLength(500)]
        public string LickSignature { get; set; } = string.Empty;
    }

    [Table("TreasuryBypassResults")]
    public class TreasuryBypassResultEntity
    {
        [Key]
        [StringLength(50)]
        public string ResultId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string RequestId { get; set; } = string.Empty;

        public bool Success { get; set; }

        /// <summary>TreasuryBypassMode enum stored as int.</summary>
        public int ExecutedMode { get; set; }

        [StringLength(100)]
        public string BridgeTransactionId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(18,4)")]
        public decimal AmountCredited { get; set; }

        [StringLength(200)]
        public string CreditedToVaultId { get; set; } = string.Empty;

        public bool FormalPostingPending { get; set; }

        public DateTime ExecutedAt { get; set; }

        [StringLength(200)]
        public string ExecutedBy { get; set; } = string.Empty;

        [StringLength(500)]
        public string LickSignature { get; set; } = string.Empty;

        /// <summary>JSON-serialized List&lt;string&gt; of errors.</summary>
        public string ErrorsJson { get; set; } = "[]";
    }

    // ─────────────────────────────────────────────────────────────────────────
    // PasaRailsSyncService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("PasaRailSyncStates")]
    public class PasaRailSyncStateEntity
    {
        [Key]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(100)]
        public string SyncId { get; set; } = string.Empty;

        [StringLength(100)]
        public string Uetr { get; set; } = string.Empty;

        /// <summary>PasaRailType enum stored as int.</summary>
        public int Rail { get; set; }

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(50)]
        public string SourceBank { get; set; } = string.Empty;

        [StringLength(50)]
        public string BeneficiaryBank { get; set; } = string.Empty;

        [StringLength(100)]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [StringLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        /// <summary>PasaRailSyncStatus enum stored as int.</summary>
        public int Status { get; set; }

        public DateTime CreatedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        /// <summary>JSON-serialized List&lt;PasaRailSyncStep&gt; + PasaRailConfig.</summary>
        public string StateJson { get; set; } = "{}";
    }

    // ─────────────────────────────────────────────────────────────────────────
    // PasaRailExecutionService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("PasaRailCrossingStates")]
    public class PasaRailCrossingStateEntity
    {
        [Key]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(100)]
        public string CrossingId { get; set; } = string.Empty;

        [StringLength(100)]
        public string Uetr { get; set; } = string.Empty;

        /// <summary>PasaRail enum stored as int.</summary>
        public int Rail { get; set; }

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(50)]
        public string SourceBank { get; set; } = string.Empty;

        [StringLength(100)]
        public string SourceAccount { get; set; } = string.Empty;

        [StringLength(50)]
        public string BeneficiaryBank { get; set; } = string.Empty;

        [StringLength(100)]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [StringLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        /// <summary>PasaRailCrossingStatusEnum stored as int.</summary>
        public int Status { get; set; }

        [StringLength(200)]
        public string? RailReference { get; set; }

        public DateTime CreatedAt { get; set; }

        public DateTime? NodeDeskCrossedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        /// <summary>JSON-serialized List&lt;PasaRailCrossingStep&gt; + PasaRailGatewayConfig.</summary>
        public string StateJson { get; set; } = "{}";
    }

    // ─────────────────────────────────────────────────────────────────────────
    // PasaBridgeService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("PasaBridgeSubmissionStates")]
    public class PasaBridgeSubmissionStateEntity
    {
        [Key]
        [StringLength(100)]
        public string SubmissionId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(100)]
        public string Uetr { get; set; } = string.Empty;

        [StringLength(20)]
        public string Rail { get; set; } = string.Empty;

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(50)]
        public string Status { get; set; } = string.Empty;

        [StringLength(200)]
        public string RailReference { get; set; } = string.Empty;

        [StringLength(1000)]
        public string ErrorMessage { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        public long DurationMs { get; set; }

        /// <summary>JSON-serialized List&lt;PasaBridgeStep&gt;.</summary>
        public string StepsJson { get; set; } = "[]";
    }

    // ─────────────────────────────────────────────────────────────────────────
    // CreditLineGovernanceService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("CreditLineGovernanceRules")]
    public class CreditLineGovernanceRuleEntity
    {
        [Key]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(50)]
        public string RuleId { get; set; } = string.Empty;

        /// <summary>SettlementStatus enum stored as int.</summary>
        public int RequiredSettlementStatus { get; set; }

        public int AccelerationWindowHours { get; set; }

        /// <summary>CreditLineGovernanceAction enum stored as int.</summary>
        public int Action { get; set; }

        public bool BlockLongTermCredit { get; set; }

        public bool AllowBridgeCreditOnly { get; set; }

        [StringLength(20)]
        public string BridgeCreditTenor { get; set; } = string.Empty;

        public bool BridgeCreditFullySecured { get; set; }

        public bool AutoCancelOnPosting { get; set; }

        [StringLength(100)]
        public string DebtKillStrategy { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }

        [StringLength(500)]
        public string LickSignature { get; set; } = string.Empty;
    }

    [Table("BridgeCreditApprovals")]
    public class BridgeCreditApprovalEntity
    {
        [Key]
        [StringLength(50)]
        public string ApprovalId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        public int TenorHours { get; set; }

        [StringLength(20)]
        public string Tenor { get; set; } = string.Empty;

        public bool FullySecured { get; set; }

        public bool AutoCancelOnPosting { get; set; }

        public bool IsActive { get; set; }

        public DateTime ApprovedAt { get; set; }

        public DateTime ExpiresAt { get; set; }

        public DateTime? CancelledAt { get; set; }

        [StringLength(500)]
        public string? CancellationReason { get; set; }

        [StringLength(500)]
        public string LickSignature { get; set; } = string.Empty;
    }

    [Table("SettlementProvenTimes")]
    public class SettlementProvenTimeEntity
    {
        [Key]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        public DateTime ProvenAt { get; set; }
    }

    // ─────────────────────────────────────────────────────────────────────────
    // AfricanPaymentRailsService
    // ─────────────────────────────────────────────────────────────────────────

    [Table("AfricanRailCrossingStates")]
    public class AfricanRailCrossingStateEntity
    {
        [Key]
        [StringLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [StringLength(100)]
        public string CrossingId { get; set; } = string.Empty;

        [StringLength(100)]
        public string Uetr { get; set; } = string.Empty;

        /// <summary>AfricanPaymentRail enum stored as int.</summary>
        public int Rail { get; set; }

        [Column(TypeName = "decimal(18,4)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(10)]
        public string SourceCountry { get; set; } = string.Empty;

        [StringLength(50)]
        public string SourceBank { get; set; } = string.Empty;

        [StringLength(100)]
        public string SourceAccount { get; set; } = string.Empty;

        [StringLength(10)]
        public string BeneficiaryCountry { get; set; } = string.Empty;

        [StringLength(50)]
        public string BeneficiaryBank { get; set; } = string.Empty;

        [StringLength(100)]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [StringLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        /// <summary>AfricanRailCrossingStatusEnum stored as int.</summary>
        public int Status { get; set; }

        [StringLength(200)]
        public string? RailReference { get; set; }

        public DateTime CreatedAt { get; set; }

        public DateTime? UpdatedAt { get; set; }

        public DateTime? NodeDeskCrossedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        /// <summary>JSON-serialized List&lt;AfricanRailCrossingStep&gt; + AfricanRailGatewayConfig.</summary>
        public string StateJson { get; set; } = "{}";
    }

    // ─────────────────────────────────────────────────────────────────────────
    // KoreDoctorGatewayResolver
    // ─────────────────────────────────────────────────────────────────────────

    [Table("GatewayOverrides")]
    public class GatewayOverrideEntity
    {
        [Key]
        [StringLength(50)]
        public string Rail { get; set; } = string.Empty;

        [Required]
        [StringLength(500)]
        public string Url { get; set; } = string.Empty;

        [StringLength(100)]
        public string Method { get; set; } = string.Empty;

        public DateTime SetAt { get; set; }
    }
}

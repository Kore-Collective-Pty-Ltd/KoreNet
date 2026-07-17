using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Artifact Link Entity - Many-to-many mapping between external artifacts and internal payments.
    /// Tracks match strength, confidence, and reasoning for audit purposes.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("artifact_link", Schema = "railsync")]
    [Index(nameof(PaymentId))]
    [Index(nameof(ExternalEventId))]
    [Index(nameof(MatchStrength))]
    [Index(nameof(ConfidenceScore))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(PaymentId), nameof(ExternalEventId), IsUnique = true)]
    public class ArtifactLinkEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the canonical payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>Reference to the external event</summary>
        [Required]
        [Column("external_event_id")]
        public Guid ExternalEventId { get; set; }

        /// <summary>Match strength tier</summary>
        [Required]
        [Column("match_strength")]
        [MaxLength(20)]
        public string MatchStrength { get; set; } = MatchStrengthLevel.WEAK;

        /// <summary>Detailed reason for the match (rules and fields used)</summary>
        [Required]
        [Column("match_reason")]
        [MaxLength(2000)]
        public string MatchReason { get; set; } = string.Empty;

        /// <summary>Confidence score (0.0 to 1.0)</summary>
        [Required]
        [Column("confidence_score")]
        [Precision(5, 4)]
        public decimal ConfidenceScore { get; set; }

        /// <summary>Matching tier that produced this link</summary>
        [Required]
        [Column("matching_tier")]
        public int MatchingTier { get; set; }

        /// <summary>Fields used for matching (JSON array)</summary>
        [Column("matched_fields_json")]
        public string? MatchedFieldsJson { get; set; }

        /// <summary>Field values that matched (JSON object)</summary>
        [Column("matched_values_json", TypeName = "jsonb")]
        public string? MatchedValuesJson { get; set; }

        /// <summary>Whether this link was created manually</summary>
        [Required]
        [Column("is_manual")]
        public bool IsManual { get; set; } = false;

        /// <summary>User who created manual link</summary>
        [Column("manual_linked_by")]
        [MaxLength(100)]
        public string? ManualLinkedBy { get; set; }

        /// <summary>Reason for manual link</summary>
        [Column("manual_link_reason")]
        [MaxLength(1000)]
        public string? ManualLinkReason { get; set; }

        /// <summary>Whether this link has been verified</summary>
        [Required]
        [Column("verified")]
        public bool Verified { get; set; } = false;

        /// <summary>Timestamp when link was verified</summary>
        [Column("verified_at")]
        public DateTime? VerifiedAt { get; set; }

        /// <summary>User who verified the link</summary>
        [Column("verified_by")]
        [MaxLength(100)]
        public string? VerifiedBy { get; set; }

        /// <summary>Whether this link has been disputed</summary>
        [Required]
        [Column("disputed")]
        public bool Disputed { get; set; } = false;

        /// <summary>Reason for dispute</summary>
        [Column("dispute_reason")]
        [MaxLength(1000)]
        public string? DisputeReason { get; set; }

        /// <summary>Amount variance detected (if any)</summary>
        [Column("amount_variance")]
        [Precision(20, 4)]
        public decimal? AmountVariance { get; set; }

        /// <summary>Variance explanation (fees, FX, etc.)</summary>
        [Column("variance_explanation")]
        [MaxLength(500)]
        public string? VarianceExplanation { get; set; }

        /// <summary>Whether variance is within tolerance</summary>
        [Column("variance_within_tolerance")]
        public bool? VarianceWithinTolerance { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to canonical payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual CanonicalPaymentEntity? Payment { get; set; }

        /// <summary>Navigation property to external event</summary>
        [ForeignKey(nameof(ExternalEventId))]
        public virtual ExternalEventEntity? ExternalEvent { get; set; }
    }

    /// <summary>Match strength level constants</summary>
    public static class MatchStrengthLevel
    {
        public const string STRONG = "STRONG";
        public const string MEDIUM = "MEDIUM";
        public const string WEAK = "WEAK";
        public const string MANUAL = "MANUAL";

        public static decimal GetMinConfidence(string strength) => strength switch
        {
            STRONG => 0.95m,
            MEDIUM => 0.75m,
            WEAK => 0.50m,
            MANUAL => 1.0m,
            _ => 0.0m
        };
    }

    /// <summary>Matching tier constants</summary>
    public static class MatchingTier
    {
        /// <summary>Tier 1: Exact match on UETR/end-to-end ID/rail tx ref</summary>
        public const int TIER_1_EXACT = 1;

        /// <summary>Tier 2: Match on identifiers + amount + currency + date window + account</summary>
        public const int TIER_2_COMPOSITE = 2;

        /// <summary>Tier 3: Narrative parsing + corridor + bank refs + fuzzy tolerances</summary>
        public const int TIER_3_FUZZY = 3;

        /// <summary>Tier 4: Manual match with evidence bundle</summary>
        public const int TIER_4_MANUAL = 4;

        public static string GetDescription(int tier) => tier switch
        {
            TIER_1_EXACT => "Exact match on UETR/end-to-end ID/rail transaction reference",
            TIER_2_COMPOSITE => "Composite match on identifiers, amount, currency, date window, and account",
            TIER_3_FUZZY => "Fuzzy match using narrative parsing, corridor, bank refs, and tolerances",
            TIER_4_MANUAL => "Manual match with evidence bundle and operator justification",
            _ => "Unknown matching tier"
        };
    }
}

using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Sentinel.Worker.Models;

/// <summary>
/// Tracks payment visibility state for the Sentinel Visibility Watchdog.
/// Monitors when payments are settled/credited but beneficiary visibility is not confirmed.
/// </summary>
[Table("payment_visibility_state")]
public class PaymentVisibilityState
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    /// <summary>
    /// Unique KoreNet transaction identifier.
    /// </summary>
    [Column("kore_id")]
    [Required]
    public Guid KoreId { get; set; }

    /// <summary>
    /// External transfer identifier (e.g., bank reference).
    /// </summary>
    [Column("transfer_id")]
    [MaxLength(100)]
    public string? TransferId { get; set; }

    /// <summary>
    /// Payment rail: EFT, SWIFT, SEPA, FEDWIRE, RTP, ACH, etc.
    /// </summary>
    [Column("rail")]
    [Required]
    [MaxLength(20)]
    public string Rail { get; set; } = string.Empty;

    /// <summary>
    /// Bank code or SWIFT BIC.
    /// </summary>
    [Column("bank")]
    [Required]
    [MaxLength(50)]
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// Beneficiary name.
    /// </summary>
    [Column("beneficiary_name")]
    [MaxLength(200)]
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Beneficiary account number.
    /// </summary>
    [Column("beneficiary_account")]
    [MaxLength(50)]
    public string? BeneficiaryAccount { get; set; }

    /// <summary>
    /// Transaction amount.
    /// </summary>
    [Column("amount", TypeName = "numeric(18,2)")]
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    [Column("currency")]
    [Required]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the payment.
    /// </summary>
    [Column("value_date")]
    public DateOnly ValueDate { get; set; }

    /// <summary>
    /// Settlement status: INITIATED, SUBMITTED, SETTLED, CREDIT_CONFIRMED.
    /// </summary>
    [Column("settlement_status")]
    [Required]
    [MaxLength(30)]
    public string SettlementStatus { get; set; } = SettlementStatuses.INITIATED;

    /// <summary>
    /// Visibility status: UNKNOWN, NOT_CONFIRMED, CONFIRMED.
    /// </summary>
    [Column("visibility_status")]
    [Required]
    [MaxLength(20)]
    public string VisibilityStatus { get; set; } = VisibilityStatuses.UNKNOWN;

    /// <summary>
    /// Evidence references as JSON: EFTConfirmationId, UETR, POPId, CreditConfirmationId, AckRefs, etc.
    /// </summary>
    [Column("evidence_refs", TypeName = "jsonb")]
    public string? EvidenceRefs { get; set; }

    /// <summary>
    /// Timestamp of the last event received for this payment.
    /// </summary>
    [Column("last_event_at")]
    public DateTime LastEventAt { get; set; }

    /// <summary>
    /// Timestamp when the payment first reached SETTLED status.
    /// </summary>
    [Column("first_settled_at")]
    public DateTime? FirstSettledAt { get; set; }

    /// <summary>
    /// Timestamp when credit was first confirmed.
    /// </summary>
    [Column("first_credit_confirmed_at")]
    public DateTime? FirstCreditConfirmedAt { get; set; }

    /// <summary>
    /// Timestamp when visibility was confirmed by beneficiary or ops.
    /// </summary>
    [Column("visibility_confirmed_at")]
    public DateTime? VisibilityConfirmedAt { get; set; }

    /// <summary>
    /// Current escalation level (0 = no escalation, 1-4 = escalation ladder).
    /// </summary>
    [Column("escalation_level")]
    public int EscalationLevel { get; set; } = 0;

    /// <summary>
    /// Timestamp when the next escalation should occur.
    /// </summary>
    [Column("next_escalation_at")]
    public DateTime? NextEscalationAt { get; set; }

    /// <summary>
    /// User or system that confirmed visibility.
    /// </summary>
    [Column("confirmed_by")]
    [MaxLength(100)]
    public string? ConfirmedBy { get; set; }

    /// <summary>
    /// Channel through which visibility was confirmed.
    /// </summary>
    [Column("confirmation_channel")]
    [MaxLength(50)]
    public string? ConfirmationChannel { get; set; }

    /// <summary>
    /// Notes from visibility confirmation.
    /// </summary>
    [Column("confirmation_note")]
    [MaxLength(1000)]
    public string? ConfirmationNote { get; set; }

    /// <summary>
    /// Record creation timestamp.
    /// </summary>
    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Record last update timestamp.
    /// </summary>
    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Settlement status constants.
/// </summary>
public static class SettlementStatuses
{
    public const string INITIATED = "INITIATED";
    public const string SUBMITTED = "SUBMITTED";
    public const string SETTLED = "SETTLED";
    public const string CREDIT_CONFIRMED = "CREDIT_CONFIRMED";
}

/// <summary>
/// Visibility status constants.
/// </summary>
public static class VisibilityStatuses
{
    public const string UNKNOWN = "UNKNOWN";
    public const string NOT_CONFIRMED = "NOT_CONFIRMED";
    public const string CONFIRMED = "CONFIRMED";
}

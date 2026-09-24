namespace KoreNet.AzureSql.Entities.Payments;

/// <summary>
/// A payment instruction: what KoreNet was asked to do. Reconciles the three
/// divergent transaction tables that exist today.
/// </summary>
/// <remarks>
/// <c>public.settlement_transactions</c> stores money as <c>numeric(18,2)</c>,
/// <c>payments_sa.transactions</c> as <c>numeric(19,4)</c>, and
/// <c>ledger_finality.transactions</c> as <c>bigint</c> minor units. Three
/// representations of the same quantity cannot all be right, and converting
/// between them silently is where precision goes missing. One representation
/// here: <c>decimal(38,4)</c>, wide enough for four-decimal rails and exact.
/// </remarks>
public sealed class PaymentInstruction
{
    public long InstructionPk { get; set; }

    /// <summary>
    /// End-to-end idempotency key, deliberately distinct from <see cref="Uetr"/> (§18A.2).
    /// A UETR identifies a payment; this identifies a submission of it, so a
    /// retried submission cannot become a second payment.
    /// </summary>
    public string IdempotencyKey { get; set; } = null!;

    public string InstructionType { get; set; } = null!;
    public string Status { get; set; } = null!;

    /// <summary>How far this record can be trusted. See <see cref="EvidenceTier"/>.</summary>
    public string Tier { get; set; } = EvidenceTier.Unclassified;

    public decimal Amount { get; set; }
    public string Currency { get; set; } = null!;
    public decimal? SettlementAmount { get; set; }
    public string? SettlementCurrency { get; set; }

    /// <summary>OUR, SHA or BEN.</summary>
    public string ChargeBearerCode { get; set; } = ChargeBearer.Shared;

    public string? DebtorAccount { get; set; }
    public string? DebtorName { get; set; }
    public string? DebtorBic { get; set; }
    public string? CreditorAccount { get; set; }
    public string? CreditorName { get; set; }
    public string? CreditorBic { get; set; }

    public string? ClearingRail { get; set; }
    public string? RemittanceInformation { get; set; }
    public DateOnly? ValueDate { get; set; }

    // The six mandatory identifiers (§7.1).
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string CorrelationId { get; set; } = null!;
    public string? ExternalReference { get; set; }

    /// <summary>Assigned by the bank. Null until supplied, never back-filled.</summary>
    public string? BankReference { get; set; }

    /// <summary>Assigned by the rail, scheme or PSP. Same rule.</summary>
    public string? ProviderReference { get; set; }

    public string? EndToEndId { get; set; }
    public string? InstructionId { get; set; }

    public DateTimeOffset CreatedAt { get; set; }
    public string CreatedBy { get; set; } = null!;

    /// <summary>Where this record came from, so a migrated row is never mistaken for a live one.</summary>
    public string? SourceSystem { get; set; }
}

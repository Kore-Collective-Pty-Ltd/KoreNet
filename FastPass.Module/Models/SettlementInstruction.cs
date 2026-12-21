using System.ComponentModel.DataAnnotations;

namespace FastPass.Module.Models;

/// <summary>
/// Immutable settlement instruction. All state transitions are recorded
/// via append-only TransitEnvelopes — the instruction itself never mutates.
/// </summary>
public sealed class SettlementInstruction
{
    [Key]
    public Guid InstructionId { get; init; } = Guid.NewGuid();

    [Required]
    public Guid CorrelationId { get; init; } = Guid.NewGuid();

    [Required, MaxLength(128)]
    public string DebtorSovereignId { get; init; } = default!;

    [Required, MaxLength(128)]
    public string CreditSovereignId { get; init; } = default!;

    [Required, MaxLength(16)]
    public string DebtorJurisdiction { get; init; } = default!;

    [Required, MaxLength(16)]
    public string CreditJurisdiction { get; init; } = default!;

    [Required]
    public decimal Amount { get; init; }

    [Required, MaxLength(8)]
    public string Currency { get; init; } = default!;

    [Required, MaxLength(16)]
    public string SettlementRail { get; init; } = "AUTO"; // AUTO | SWIFT | SAHARA | RTGS | INTERNAL

    [Required, MaxLength(64)]
    public string Reference { get; init; } = default!;

    [MaxLength(2048)]
    public string? RemittanceInfo { get; init; }

    [Required]
    public DateTimeOffset SubmittedAt { get; init; } = DateTimeOffset.UtcNow;

    [Required, MaxLength(32)]
    public string State { get; set; } = SettlementState.Submitted;

    public DateTimeOffset? FinalizedAt { get; set; }

    [MaxLength(2048)]
    public string? FailureReason { get; set; }

    public IList<TransitEnvelope> TransitLog { get; init; } = new List<TransitEnvelope>();

    public bool IsFinal =>
        State == SettlementState.Final || State == SettlementState.Failed;
}

public static class SettlementState
{
    public const string Submitted = "SUBMITTED";
    public const string TreatyValidated = "TREATY_VALIDATED";
    public const string LiquidityReserved = "LIQUIDITY_RESERVED";
    public const string RailSelected = "RAIL_SELECTED";
    public const string OperatorGate = "OPERATOR_GATE";
    public const string InTransit = "IN_TRANSIT";
    public const string Confirmed = "CONFIRMED";
    public const string Final = "FINAL";
    public const string Failed = "FAILED";
}

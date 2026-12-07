namespace Common.Fabric.Finality.NostroFfc;

/// <summary>Immutable KoreNet trace key (payment ID + correlation ID or UETR). Bank references map to it, never replace it.</summary>
public sealed record FinalityTraceKey(string PaymentId, string? CorrelationId, string? Uetr)
{
    public bool IsValid =>
        !string.IsNullOrWhiteSpace(PaymentId)
        && (!string.IsNullOrWhiteSpace(CorrelationId) || !string.IsNullOrWhiteSpace(Uetr));

    public bool Binds(string? correlation) =>
        !string.IsNullOrWhiteSpace(correlation)
        && (string.Equals(correlation, CorrelationId, StringComparison.OrdinalIgnoreCase)
            || string.Equals(correlation, Uetr, StringComparison.OrdinalIgnoreCase));
}

/// <summary>CoreLedger originating instruction (UPL-preserved FFC details).</summary>
public sealed record CoreLedgerInstruction(
    string InstructionId,
    string InstructionHash,
    decimal Amount,
    string Currency,
    string FfcBeneficiaryAccount,
    string? FfcReference,
    string? AccountPairingReference);

/// <summary>TRN dispatch record.</summary>
public sealed record TransportDispatchEvidence(
    string DispatchReference, string DestinationProxy, DateTimeOffset DispatchedAtUtc, string CorrelationId);

public enum InstitutionalReturnKind { Acknowledgement, Rejection, Return }

/// <summary>RTN authenticated institutional return. Original bank status meaning is preserved verbatim.</summary>
public sealed record InstitutionalReturnEvidence(
    string BankReference,
    string Issuer,
    string StatusMeaning,
    InstitutionalReturnKind Kind,
    bool Authenticated,
    string CorrelationId,
    DateTimeOffset ReceivedAtUtc);

/// <summary>Booking A — correspondent credit of the serviced nostro/vostro account.</summary>
public sealed record BookingAEvidence(
    string BookingReference,
    string ServicedAccount,
    decimal Amount,
    string Currency,
    DateOnly ValueDate,
    string? FfcReference,
    bool Booked,
    bool ReconciledToNostroMirror,
    string Issuer,
    bool Authenticated);

/// <summary>Booking B — beneficiary-account bank credit under the FFC instruction.</summary>
public sealed record BookingBEvidence(
    string BookingReference,
    string BeneficiaryAccount,
    decimal Amount,
    string Currency,
    DateOnly ValueDate,
    string? FfcReference,
    string? LinkedBookingAReference,
    bool Booked,
    string Issuer,
    bool Authenticated);

/// <summary>Account-bank availability evidence (holds, partial release, charges, FX).</summary>
public sealed record AvailabilityEvidence(
    string Reference, decimal AvailableAmount, string Currency, bool HoldOutstanding, string Issuer, bool Authenticated);

/// <summary>DLT commit proof, mandatory only where the route rules require it.</summary>
public sealed record DltCommitProof(string TxHash, string NetworkId, string FinalizedBlock, string PayloadDigest);

/// <summary>Ledger Truth Mesh reconciliation record.</summary>
public sealed record ReconciliationEvidence(
    string ReconciliationId, bool Reconciled, IReadOnlyList<string> UndispositionedContradictions);

/// <summary>Route-specific finality rules.</summary>
public sealed record FinalityRouteRules(
    string RuleId, string RuleVersion, bool RequiresDltCommit, bool RequiresAvailability = true);

/// <summary>Every piece of evidence collected for one trace key. Absent evidence is null, never defaulted.</summary>
public sealed record NostroFfcEvidenceBundle(
    FinalityTraceKey Trace,
    CoreLedgerInstruction? Instruction,
    TransportDispatchEvidence? Dispatch,
    IReadOnlyList<InstitutionalReturnEvidence> Returns,
    BookingAEvidence? BookingA,
    BookingBEvidence? BookingB,
    AvailabilityEvidence? Availability,
    DltCommitProof? Dlt,
    ReconciliationEvidence? Reconciliation);

/// <summary>§4 operator statuses, ordered by strength of proof.</summary>
public enum OperatorFinalityStatus
{
    NoEvidence = 0,
    Dispatched = 1,
    ReceivedByBank = 2,
    NostroFundedFfcPending = 3,
    BeneficiaryPosted = 4,
    FundsAvailable = 5,
    PaymentFinalityVerified = 6,
    RejectedOrReturned = -1,
}

public enum LedgerFinalityDecisionKind { FINAL, PARTIAL, UNKNOWN, EXCEPTION }

public static class SentinelFinalityCaseReasons
{
    public const string BookingBMissing = "BOOKING_B_MISSING";
    public const string BookingBUnlinked = "BOOKING_B_UNLINKED";
    public const string LedgerTruthConflict = "LEDGER_TRUTH_CONFLICT";
    public const string DltCommitMissing = "DLT_COMMIT_MISSING";
    public const string RejectedOrReturned = "REJECTED_OR_RETURNED";
}

/// <summary>Explicit Ledger Finality Mesh decision for one trace key.</summary>
public sealed record LedgerFinalityDecision(
    FinalityTraceKey Trace,
    OperatorFinalityStatus Status,
    string OperatorLabel,
    LedgerFinalityDecisionKind Decision,
    IReadOnlyList<string> EvidenceReferences,
    IReadOnlyList<string> Missing,
    IReadOnlyList<string> Contradictions,
    string? SentinelCaseReason,
    string RuleId,
    string RuleVersion,
    string Decider,
    DateTimeOffset DecidedAtUtc,
    string DecisionHash);

/// <summary>Sentinel operations case for missing or conflicting finality evidence.</summary>
public sealed record SentinelFinalityCase(
    string CaseKey,
    FinalityTraceKey Trace,
    string Reason,
    string OperatorLabel,
    IReadOnlyList<string> Missing,
    IReadOnlyList<string> Contradictions,
    IReadOnlyList<string> EvidenceReferences,
    string RequiredAction,
    DateTimeOffset OpenedAtUtc);

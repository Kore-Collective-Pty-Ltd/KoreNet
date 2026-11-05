using Common.Fabric.ObserverNode.Models;

namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>
/// A submission of external payment evidence into the confirmation engine.
/// <paramref name="Observation"/> is the observer-tier record carrying the
/// actual provenance; <paramref name="EvidenceType"/> declares which message
/// kind the observation represents. The engine trusts the observed
/// provenance class, never the declared type alone.
/// </summary>
public sealed record PaymentEvidenceSubmission(
    PaymentReference Reference,
    PaymentEvidenceType EvidenceType,
    ObservedEvidence Observation);

/// <summary>Terminal outcome for a payment that can no longer reach finality.</summary>
public enum PaymentTerminalOutcome
{
    None,
    RejectedOrReturned,
}

/// <summary>
/// The evolving confirmation record for one payment. Immutable; every
/// accepted evidence item produces a new record. Advances are recorded in
/// <see cref="Advancements"/> with full provenance — the state machine never
/// moves without an advancement naming its evidence and asserting party.
/// </summary>
public sealed record PaymentConfirmationRecord(
    PaymentReference Reference,
    FinalityState CurrentState,
    IReadOnlyList<FinalityAdvancement> Advancements,
    IReadOnlyList<string> ObservationIds,
    PaymentTerminalOutcome Terminal,
    DateTimeOffset UpdatedAtUtc)
{
    /// <summary>
    /// Observations recorded that carried internal or self-reported provenance.
    /// They are remembered so downstream consumers can see that weaker-class
    /// evidence arrived — recording it is honest; upgrading it is not.
    /// </summary>
    public IReadOnlyList<string> InternalObservationIds { get; init; } = [];

    /// <summary>A fresh record pending its first external evidence.</summary>
    public static PaymentConfirmationRecord Initial(PaymentReference reference, DateTimeOffset nowUtc) =>
        new(reference, FinalityState.PendingEvidence,
            Array.Empty<FinalityAdvancement>(), Array.Empty<string>(),
            PaymentTerminalOutcome.None, nowUtc);

    /// <summary>True once a terminal outcome has been recorded.</summary>
    public bool IsTerminal => Terminal != PaymentTerminalOutcome.None;
}

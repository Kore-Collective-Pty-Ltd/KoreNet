using Common.Fabric.PaymentConfirmation.Models;

namespace Common.Fabric.PaymentConfirmation.Interfaces;

/// <summary>Outcome of one evidence submission.</summary>
public sealed record RecordEvidenceResult(
    bool Accepted,
    string? RejectionReason,
    PaymentConfirmationRecord? Confirmation)
{
    public static RecordEvidenceResult Ok(PaymentConfirmationRecord c) => new(true, null, c);
    public static RecordEvidenceResult Reject(string reason, PaymentConfirmationRecord? c = null) =>
        new(false, reason, c);
}

/// <summary>
/// Ingests external payment evidence and drives the finality state machine.
/// Fails closed: invalid references, unaccepted evidence types, wrong-class
/// provenance and out-of-order submissions are rejected, never coerced.
/// </summary>
public interface IPaymentConfirmationEngine
{
    /// <summary>
    /// Record one evidence observation. Idempotent on
    /// <see cref="ObserverNode.Models.ObservedEvidence.ObservationId"/> — a
    /// repeat submission returns the existing record unchanged.
    /// </summary>
    Task<RecordEvidenceResult> RecordEvidenceAsync(
        PaymentEvidenceSubmission submission, CancellationToken ct = default);

    /// <summary>Fetch the confirmation record for a reference, or null.</summary>
    Task<PaymentConfirmationRecord?> GetAsync(PaymentReference reference, CancellationToken ct = default);
}

/// <summary>Append-only evidence/confirmation store. Implementations must dedupe on ObservationId.</summary>
public interface IPaymentEvidenceStore
{
    /// <summary>Look up a record by correlation reference.</summary>
    Task<PaymentConfirmationRecord?> GetAsync(PaymentReference reference, CancellationToken ct = default);

    /// <summary>
    /// Persist a record. Returns false when <paramref name="observationId"/>
    /// was already recorded for this payment (idempotent no-op).
    /// </summary>
    Task<bool> SaveAsync(PaymentConfirmationRecord record, string observationId, CancellationToken ct = default);
}

/// <summary>Resolves the rail contract governing a payment.</summary>
public interface IFinalityEvaluator
{
    /// <summary>The rail profile for <paramref name="railIdentifier"/>, or null when unknown.</summary>
    RailFinalityProfile? Resolve(string? railIdentifier);
}

using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>Adapter submission outcome.</summary>
public enum AdapterOutcome
{
    /// <summary>Rail accepted the instruction (authenticated ack/reference returned).</summary>
    Accepted,

    /// <summary>Rail returned an authenticated rejection. Deterministic; no retry.</summary>
    Rejected,

    /// <summary>
    /// Outcome unknown (timeout, lost ack). MUST NOT be retried blindly — the
    /// transfer goes to RECONCILING and QueryOutcomeAsync resolves it.
    /// </summary>
    Unknown
}

public sealed class AdapterSubmissionResult
{
    public AdapterOutcome Outcome { get; init; }

    /// <summary>External reference: UETR, provider payment id, or DLT transaction hash.</summary>
    public string? ExternalReference { get; init; }

    /// <summary>Kind: UETR, PROVIDER_REF, TX_HASH.</summary>
    public string? ExternalReferenceKind { get; init; }

    /// <summary>Rejection / failure detail.</summary>
    public string? Error { get; init; }

    /// <summary>External evidence hash where the rail supplies one.</summary>
    public string? EvidenceHash { get; init; }

    /// <summary>
    /// True only when the rail's response carries authenticated evidence that
    /// the payment is ALREADY settled externally (e.g. the monolith payments
    /// pipeline reporting is_settled). Submission acceptance alone is NOT
    /// external settlement — it never sets this flag.
    /// </summary>
    public bool ExternallySettled { get; init; }

    public static AdapterSubmissionResult Accepted(string externalRef, string kind, string? evidenceHash = null, bool externallySettled = false) =>
        new() { Outcome = AdapterOutcome.Accepted, ExternalReference = externalRef,
                ExternalReferenceKind = kind, EvidenceHash = evidenceHash,
                ExternallySettled = externallySettled };

    public static AdapterSubmissionResult Rejected(string error) =>
        new() { Outcome = AdapterOutcome.Rejected, Error = error };

    public static AdapterSubmissionResult Unknown(string? partialRef = null, string? error = null) =>
        new() { Outcome = AdapterOutcome.Unknown, ExternalReference = partialRef, Error = error };
}

/// <summary>Result of an outcome query during RECONCILING.</summary>
public sealed class OutcomeQueryResult
{
    /// <summary>True = externally settled (with evidence); False = definitively failed.</summary>
    public bool Settled { get; init; }
    public bool Failed { get; init; }
    public string? ExternalReference { get; init; }
    public string? ExternalReferenceKind { get; init; }
    public string? EvidenceHash { get; init; }
    public string? Detail { get; init; }

    public static OutcomeQueryResult SettledResult(string extRef, string kind, string? hash = null) =>
        new() { Settled = true, ExternalReference = extRef, ExternalReferenceKind = kind, EvidenceHash = hash };
    public static OutcomeQueryResult FailedResult(string detail) =>
        new() { Failed = true, Detail = detail };
    public static OutcomeQueryResult StillUnknown => new();
}

/// <summary>
/// Unified route-adapter interface. Every execution rail implements this.
/// Idempotency is mandatory: an adapter receiving the same idempotencyKey must
/// not produce a second economic transfer.
/// </summary>
public interface IRouteAdapter
{
    /// <summary>Rail served (StpRails constant).</summary>
    string Rail { get; }

    /// <summary>Provider inside the rail (e.g. institution/partner identifier).</summary>
    string Provider { get; }

    /// <summary>
    /// Mandatory routing attributes for this rail. Missing attributes →
    /// REJECT_ROUTING_DATA before submission; a missing-field instruction is
    /// never placed on the wire.
    /// </summary>
    IReadOnlyList<string> RequiredRoutingAttributes { get; }

    /// <summary>Rail eligibility check — currency/amount/destination rules.</summary>
    bool IsEligible(CanonicalTransfer transfer);

    /// <summary>
    /// Submit the transfer to the rail. Implementations propagate the
    /// idempotencyKey and correlationId end-to-end and never mutate the
    /// economic instruction.
    /// </summary>
    Task<AdapterSubmissionResult> SubmitAsync(CanonicalTransfer transfer, CancellationToken ct);

    /// <summary>Query the rail for the true outcome during RECONCILING.</summary>
    Task<OutcomeQueryResult> QueryOutcomeAsync(CanonicalTransfer transfer, CancellationToken ct);
}

/// <summary>
/// Base adapter: enforces required-routing-field validation and idempotent
/// submission tracking so no adapter can double-execute an economic transfer.
/// External connectivity is delegated to DispatchExternalAsync — real adapters
/// override it; tests substitute deterministic behaviour.
/// </summary>
public abstract class RouteAdapterBase : IRouteAdapter
{
    private readonly object _submitLock = new();
    private readonly Dictionary<string, AdapterSubmissionResult> _submissions = new(StringComparer.Ordinal);

    public abstract string Rail { get; }
    public abstract string Provider { get; }
    public abstract IReadOnlyList<string> RequiredRoutingAttributes { get; }

    public virtual bool IsEligible(CanonicalTransfer transfer) => true;

    public async Task<AdapterSubmissionResult> SubmitAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var missing = RequiredRoutingAttributes
            .Where(a => !transfer.RoutingAttributes.TryGetValue(a, out var v) || string.IsNullOrWhiteSpace(v))
            .ToList();
        if (missing.Count > 0)
            throw StpException.RoutingData(string.Join(", ", missing));

        // Idempotent submission: same idempotencyKey replays the recorded result.
        lock (_submitLock)
        {
            if (_submissions.TryGetValue(transfer.IdempotencyKey, out var prior))
                return prior;
        }

        var result = await DispatchExternalAsync(transfer, ct);

        lock (_submitLock)
        {
            // Accepted/Rejected are recorded. Unknown is NOT recorded as a result —
            // it resolves via QueryOutcomeAsync, and a later resolve-attempt may
            // legitimately re-query. Never a blind resend.
            if (result.Outcome != AdapterOutcome.Unknown)
                _submissions[transfer.IdempotencyKey] = result;
        }
        return result;
    }

    public virtual Task<OutcomeQueryResult> QueryOutcomeAsync(CanonicalTransfer transfer, CancellationToken ct)
        => QueryExternalOutcomeAsync(transfer, ct);

    /// <summary>Perform the actual external submission.</summary>
    protected abstract Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct);

    /// <summary>Query the provider for outcome evidence.</summary>
    protected virtual Task<OutcomeQueryResult> QueryExternalOutcomeAsync(
        CanonicalTransfer transfer, CancellationToken ct)
        => Task.FromResult(OutcomeQueryResult.StillUnknown);
}

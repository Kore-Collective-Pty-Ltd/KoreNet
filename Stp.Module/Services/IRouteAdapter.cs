using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>Adapter submission outcome.</summary>
public enum AdapterSubmissionOutcome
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
    public AdapterSubmissionOutcome Outcome { get; init; }

    /// <summary>External reference: UETR, provider payment id, or DLT transaction hash.</summary>
    public string? ExternalReference { get; init; }

    /// <summary>Kind: UETR, PROVIDER_REF, TX_HASH.</summary>
    public string? ExternalReferenceKind { get; init; }

    /// <summary>Rejection / failure detail.</summary>
    public string? Error { get; init; }

    /// <summary>External evidence hash where the rail supplies one.</summary>
    public string? EvidenceHash { get; init; }

    public static AdapterSubmissionResult Accepted(string externalRef, string kind, string? evidenceHash = null) =>
        new() { Outcome = AdapterSubmissionOutcome.Accepted, ExternalReference = externalRef,
                ExternalReferenceKind = kind, EvidenceHash = evidenceHash };

    public static AdapterSubmissionResult Rejected(string error) =>
        new() { Outcome = AdapterSubmissionOutcome.Rejected, Error = error };

    public static AdapterSubmissionResult Unknown(string? partialRef = null, string? error = null) =>
        new() { Outcome = AdapterSubmissionOutcome.Unknown, ExternalReference = partialRef, Error = error };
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
    private readonly IRailGateway? _gateway;

    protected RouteAdapterBase(IRailGateway? gateway = null) => _gateway = gateway;

    public abstract string Rail { get; }
    public abstract string Provider { get; }
    public abstract IReadOnlyList<string> RequiredRoutingAttributes { get; }

    public virtual bool IsEligible(CanonicalTransfer transfer) => true;

    /// <summary>
    /// Dispatch through the provisioned <see cref="IRailGateway"/>. When no certified
    /// gateway is provisioned the outcome is honest <see cref="AdapterSubmissionOutcome.Unknown"/> —
    /// submission references are never fabricated locally.
    /// </summary>
    protected async Task<AdapterSubmissionResult> DispatchViaGatewayAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        if (_gateway is null)
            return AdapterSubmissionResult.Unknown(error: $"{Rail}: no rail gateway provisioned");

        var submission = await _gateway.SendAsync(transfer, transfer.IdempotencyKey, ct);
        return submission.Outcome switch
        {
            AdapterOutcomeKind.Accepted => AdapterSubmissionResult.Accepted(
                submission.ExternalReference ?? transfer.PaymentId,
                submission.ExternalReferenceKind ?? "PROVIDER_REF"),
            AdapterOutcomeKind.Rejected => AdapterSubmissionResult.Rejected(
                submission.Detail ?? "rail rejected"),
            AdapterOutcomeKind.NetworkFailure => AdapterSubmissionResult.Unknown(
                submission.ExternalReference, submission.Detail ?? "network failure"),
            _ => AdapterSubmissionResult.Unknown(submission.ExternalReference, submission.Detail)
        };
    }

    /// <summary>Query the provisioned gateway for authenticated outcome evidence.</summary>
    protected async Task<OutcomeQueryResult> QueryViaGatewayAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        if (_gateway is null)
            return OutcomeQueryResult.StillUnknown;

        var outcome = await _gateway.QueryAsync(transfer, transfer.ExternalReference, ct);
        return outcome.Outcome switch
        {
            AdapterOutcomeKind.Accepted => OutcomeQueryResult.SettledResult(
                outcome.ExternalReference ?? string.Empty,
                outcome.ExternalReferenceKind ?? "PROVIDER_REF",
                outcome.ExternalEvidenceHash),
            AdapterOutcomeKind.Rejected => OutcomeQueryResult.FailedResult(
                outcome.Detail ?? "rail rejected"),
            _ => OutcomeQueryResult.StillUnknown
        };
    }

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
            if (result.Outcome != AdapterSubmissionOutcome.Unknown)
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
        => QueryViaGatewayAsync(transfer, ct);
}

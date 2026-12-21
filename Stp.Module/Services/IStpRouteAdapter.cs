using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Unified route adapter contract (handoff routeEngine). One adapter per
/// rail/provider pair. Adapters validate rail-mandatory routing data,
/// submit idempotently, and report deterministic outcomes — an adapter never
/// "holds" a transfer; it accepts, rejects, or reports the outcome unknown.
/// </summary>
public interface IStpRouteAdapter
{
    /// <summary>Rail this adapter serves (StpRails).</summary>
    string Rail { get; }

    /// <summary>Provider/institution inside the rail.</summary>
    string Provider { get; }

    /// <summary>Eligibility check for this transfer on this route.</summary>
    bool IsEligible(CanonicalTransfer transfer);

    /// <summary>
    /// Validate rail-mandatory routing data. Throws StpException with
    /// REJECT_ROUTING_DATA on any missing mandatory field — submission is
    /// blocked when required routing fields are absent.
    /// </summary>
    void ValidateRoutingData(CanonicalTransfer transfer);

    /// <summary>
    /// Submit the transfer to the rail idempotently. The caller's
    /// idempotencyKey MUST be propagated to the rail so a replay cannot
    /// produce a second economic transfer.
    /// </summary>
    Task<AdapterSubmission> SubmitAsync(CanonicalTransfer transfer, CancellationToken ct);

    /// <summary>
    /// Query the authenticated outcome of a previously submitted transfer.
    /// Used by unknown-outcome resolution — never resubmits.
    /// </summary>
    Task<AdapterOutcome> QueryOutcomeAsync(CanonicalTransfer transfer, CancellationToken ct);
}

/// <summary>Result of a rail submission.</summary>
public sealed class AdapterSubmission
{
    public required AdapterOutcomeKind Outcome { get; init; }

    /// <summary>External reference captured at submission (UETR, provider ref, tx hash).</summary>
    public string? ExternalReference { get; init; }

    /// <summary>Kind of external reference: UETR, PROVIDER_REF, TX_HASH.</summary>
    public string? ExternalReferenceKind { get; init; }

    /// <summary>Rejection/failure detail for deterministic exception mapping.</summary>
    public string? Detail { get; init; }

    public static AdapterSubmission Accepted(string externalRef, string kind) => new()
    {
        Outcome = AdapterOutcomeKind.Accepted,
        ExternalReference = externalRef,
        ExternalReferenceKind = kind
    };

    public static AdapterSubmission Rejected(string detail) => new()
    {
        Outcome = AdapterOutcomeKind.Rejected,
        Detail = detail
    };

    public static AdapterSubmission Unknown(string detail) => new()
    {
        Outcome = AdapterOutcomeKind.Unknown,
        Detail = detail
    };

    public static AdapterSubmission NetworkFailed(string detail) => new()
    {
        Outcome = AdapterOutcomeKind.NetworkFailure,
        Detail = detail
    };
}

public enum AdapterOutcomeKind
{
    /// <summary>Rail accepted the instruction for clearing/settlement.</summary>
    Accepted,

    /// <summary>Rail returned an authenticated rejection. Terminal FAILED_EXTERNAL.</summary>
    Rejected,

    /// <summary>Outcome could not be determined (timeout, ambiguous reply). RECONCILING.</summary>
    Unknown,

    /// <summary>DLT network failure. FAILED_NETWORK.</summary>
    NetworkFailure
}

/// <summary>Outcome of an authenticated status query.</summary>
public sealed class AdapterOutcome
{
    public required AdapterOutcomeKind Outcome { get; init; }
    public string? ExternalReference { get; init; }
    public string? ExternalReferenceKind { get; init; }
    public string? Detail { get; init; }
    public DateTimeOffset? ExternallySettledAtUtc { get; init; }
    public string? ExternalEvidenceHash { get; init; }
}

/// <summary>
/// External connectivity seam for a rail — the wire-level gateway an adapter
/// delegates to after validation. Tests substitute fakes; production binds the
/// certified rail client. Keeping this separate means adapters never contain
/// transport logic and every adapter shares one idempotent submission shape.
/// </summary>
public interface IRailGateway
{
    Task<AdapterSubmission> SendAsync(CanonicalTransfer transfer, string idempotencyKey, CancellationToken ct);
    Task<AdapterOutcome> QueryAsync(CanonicalTransfer transfer, string? externalReference, CancellationToken ct);
}

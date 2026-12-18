using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Mqsga;

namespace KoreNet.OmegaEngine.Omega777;

public enum ReleaseVerdict { Go, NoGo }

/// <summary>A signature over a decision's commitment hash, produced by an <see cref="ISealSigner"/>.</summary>
public sealed record ReleaseSignature(string SignerIdentity, string Signature);

/// <summary>
/// OmegaSupreme — a signed GO/NO-GO decision bound to one exact release
/// digest, one environment and an explicit list of authorised routes. A GO
/// for some routes is a partial GO: every route not listed stays blocked.
/// The owner authorisation and the independent approvals sign the same
/// commitment but are verified separately — owner authority never counts as
/// independent approval. A GO authorises route activation only; it never
/// authorises a payment (that is OmegaSovereign's mandate check).
/// </summary>
public sealed record ScopedReleaseDecision(
    string DecisionId,
    ReleaseVerdict Verdict,
    string ReleaseDigest,
    string Environment,
    IReadOnlyList<string> AuthorisedRoutes,
    DateTimeOffset IssuedAtUtc,
    DateTimeOffset ExpiresAtUtc,
    ReleaseSignature? OwnerAuthorisation,
    IReadOnlyList<ReleaseSignature> IndependentApprovals)
{
    public const string SchemaVersion = "omega-supreme.release-decision.v1";

    /// <summary>Deterministic canonical form of every signed field.</summary>
    public string CanonicalPayload() => string.Join('\n',
        SchemaVersion,
        DecisionId,
        Verdict.ToString(),
        ReleaseDigest,
        Environment,
        string.Join(',', AuthorisedRoutes.Order(StringComparer.Ordinal)),
        IssuedAtUtc.UtcDateTime.ToString("O"),
        ExpiresAtUtc.UtcDateTime.ToString("O"));

    public byte[] CommitmentHash() => SHA256.HashData(Encoding.UTF8.GetBytes(CanonicalPayload()));

    /// <summary>Signs this decision's commitment with <paramref name="signer"/>.</summary>
    public ReleaseSignature SignWith(ISealSigner signer) =>
        new(signer.SignerIdentity, signer.Sign(CommitmentHash()));
}

/// <summary>A registered independent approver and the permissions MQSGA independence requires.</summary>
public sealed record ReleaseApprover(ISealSigner Verifier, IReadOnlyList<string> Permissions);

/// <summary>
/// Trusted verification material for release decisions. Key material is
/// injected by the host (Key Vault / HSM); this registry holds verifiers only.
/// </summary>
public sealed class ReleaseAuthorityTrust
{
    private readonly Dictionary<string, ISealSigner> _owners;
    private readonly Dictionary<string, ReleaseApprover> _approvers;

    public ReleaseAuthorityTrust(
        IEnumerable<ISealSigner> owners,
        IEnumerable<ReleaseApprover> approvers,
        int requiredIndependentApprovals)
    {
        if (requiredIndependentApprovals < 1)
            throw new ArgumentOutOfRangeException(nameof(requiredIndependentApprovals),
                "at least one independent approval is always required");
        _owners = owners.ToDictionary(o => o.SignerIdentity, StringComparer.OrdinalIgnoreCase);
        _approvers = approvers.ToDictionary(a => a.Verifier.SignerIdentity, StringComparer.OrdinalIgnoreCase);
        RequiredIndependentApprovals = requiredIndependentApprovals;
    }

    /// <summary>An empty trust: no decision ever verifies (fail-closed host default).</summary>
    public static ReleaseAuthorityTrust Empty { get; } = new([], [], 1);

    public int RequiredIndependentApprovals { get; }

    internal bool TryGetOwner(string identity, out ISealSigner owner) =>
        _owners.TryGetValue(identity, out owner!);

    internal bool TryGetApprover(string identity, out ReleaseApprover approver) =>
        _approvers.TryGetValue(identity, out approver!);
}

/// <summary>Verifies a scoped decision against the runtime release and a specific route.</summary>
public sealed partial class ReleaseAuthorityVerifier(ReleaseAuthorityTrust trust)
{
    [GeneratedRegex("^sha256:[0-9a-f]{64}$")]
    private static partial Regex DigestFormat();

    public static bool IsWellFormedDigest(string? digest) =>
        digest is not null && DigestFormat().IsMatch(digest);

    public ControlDecision VerifyForRoute(
        ScopedReleaseDecision? decision,
        IRuntimeReleaseIdentity runtime,
        string routeId,
        DateTimeOffset nowUtc)
    {
        const string control = Omega777Controls.SupremeReleaseBinding;
        if (decision is null)
            return ControlDecision.Deny(control, "no scoped release decision recorded");
        if (decision.Verdict != ReleaseVerdict.Go)
            return ControlDecision.Deny(control, $"release decision {decision.DecisionId} is NO-GO");

        var signatures = VerifySignatures(decision);
        if (!signatures.Allowed)
            return signatures;

        if (nowUtc < decision.IssuedAtUtc || nowUtc >= decision.ExpiresAtUtc)
            return ControlDecision.Deny(control, $"release decision {decision.DecisionId} is outside its validity window");
        if (!IsWellFormedDigest(decision.ReleaseDigest) || !IsWellFormedDigest(runtime.ReleaseDigest))
            return ControlDecision.Deny(control, "release digest is not a well-formed sha256 digest");
        if (!string.Equals(decision.ReleaseDigest, runtime.ReleaseDigest, StringComparison.Ordinal))
            return ControlDecision.Deny(control, "release digest mismatch: decision does not cover the running release");
        if (!string.Equals(decision.Environment, runtime.Environment, StringComparison.Ordinal))
            return ControlDecision.Deny(control, "environment mismatch: decision does not cover this environment");
        if (!decision.AuthorisedRoutes.Contains(routeId, StringComparer.Ordinal))
            return ControlDecision.Deny(control, $"route {routeId} is excluded from the GO scope");

        return ControlDecision.Allow(control);
    }

    private ControlDecision VerifySignatures(ScopedReleaseDecision decision)
    {
        const string control = Omega777Controls.SupremeReleaseBinding;
        var hash = decision.CommitmentHash();

        var owner = decision.OwnerAuthorisation;
        if (owner is null
            || !trust.TryGetOwner(owner.SignerIdentity, out var ownerVerifier)
            || !ownerVerifier.Verify(hash, owner.Signature))
            return ControlDecision.Deny(control, "owner authorisation missing or not verifiable");

        var subject = new MqsgaSubject(decision.DecisionId, owner.SignerIdentity, [owner.SignerIdentity]);
        var independent = 0;
        foreach (var approval in decision.IndependentApprovals
                     .DistinctBy(a => a.SignerIdentity, StringComparer.OrdinalIgnoreCase))
        {
            if (!trust.TryGetApprover(approval.SignerIdentity, out var approver)
                || !approver.Verifier.Verify(hash, approval.Signature))
                continue;
            try
            {
                MqsgaAuditEngine.RequireIndependent(
                    subject, new MqsgaAuditor(approval.SignerIdentity, approver.Permissions));
            }
            catch (InvalidOperationException)
            {
                continue;
            }
            independent++;
        }

        return independent >= trust.RequiredIndependentApprovals
            ? ControlDecision.Allow(control)
            : ControlDecision.Deny(control,
                $"independent approval missing: {independent} of {trust.RequiredIndependentApprovals} verified");
    }
}

public interface IReleaseDecisionStore
{
    Task SaveAsync(ScopedReleaseDecision decision, CancellationToken ct = default);
    Task<ScopedReleaseDecision?> GetAsync(string decisionId, CancellationToken ct = default);
}

public sealed class InMemoryReleaseDecisionStore : IReleaseDecisionStore
{
    private readonly ConcurrentDictionary<string, ScopedReleaseDecision> _decisions = new(StringComparer.Ordinal);

    public Task SaveAsync(ScopedReleaseDecision decision, CancellationToken ct = default)
    {
        // Decisions are immutable once recorded; a different body under the same id is refused.
        var stored = _decisions.GetOrAdd(decision.DecisionId, decision);
        if (!string.Equals(stored.CanonicalPayload(), decision.CanonicalPayload(), StringComparison.Ordinal))
            throw new InvalidOperationException($"release decision {decision.DecisionId} already recorded with different content");
        return Task.CompletedTask;
    }

    public Task<ScopedReleaseDecision?> GetAsync(string decisionId, CancellationToken ct = default) =>
        Task.FromResult(_decisions.TryGetValue(decisionId, out var d) ? d : null);
}

public enum RouteState { Inactive, Active, Suspended }

/// <summary>
/// The conditions under which a route was approved. OmegaAssurance compares
/// continuous observations against exactly these values.
/// </summary>
public sealed record RouteApprovalConditions(
    string ExpectedCertificateSha256,
    string? ExpectedHostKeySha256,
    IReadOnlyList<string> MandateIds);

public sealed record RouteActivation(
    string RouteId,
    RouteState State,
    string Environment,
    string ReleaseDigest,
    string DecisionId,
    RouteApprovalConditions Conditions,
    DateTimeOffset ChangedAtUtc,
    string ChangedBy,
    string? SuspensionReason);

public interface IRouteRegistry
{
    Task<RouteActivation?> GetAsync(string routeId, CancellationToken ct = default);
    Task SaveAsync(RouteActivation activation, CancellationToken ct = default);
}

public sealed class InMemoryRouteRegistry : IRouteRegistry
{
    private readonly ConcurrentDictionary<string, RouteActivation> _routes = new(StringComparer.Ordinal);

    public Task<RouteActivation?> GetAsync(string routeId, CancellationToken ct = default) =>
        Task.FromResult(_routes.TryGetValue(routeId, out var r) ? r : null);

    public Task SaveAsync(RouteActivation activation, CancellationToken ct = default)
    {
        _routes[activation.RouteId] = activation;
        return Task.CompletedTask;
    }
}

public sealed record RouteActivationRequest(
    string RouteId,
    string RequestedBy,
    ExecutionPath Path,
    string CorrelationId,
    RouteApprovalConditions Conditions,
    ScopedReleaseDecision Decision);

/// <summary>
/// OmegaSupreme route-activation entry point. Operator and automated paths
/// both call this — there is no other way to make a route Active. Activation
/// requires a verified scoped GO covering the running release, this
/// environment and this route, and (for a suspended route) every
/// OmegaAssurance finding cleared by fresh evidence.
/// </summary>
public sealed class RouteActivationService(
    ReleaseAuthorityVerifier verifier,
    IRuntimeReleaseIdentity runtime,
    IReleaseDecisionStore decisions,
    IRouteRegistry routes,
    IRouteFindingStore findings,
    IOmega777AuditSink audit,
    TimeProvider? clock = null)
{
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public async Task<ControlDecision> ActivateAsync(RouteActivationRequest request, CancellationToken ct = default)
    {
        var now = _clock.GetUtcNow();
        var decision = verifier.VerifyForRoute(request.Decision, runtime, request.RouteId, now);

        if (decision.Allowed && string.IsNullOrWhiteSpace(request.Conditions.ExpectedCertificateSha256))
            decision = ControlDecision.Deny(Omega777Controls.SupremeRouteActivation,
                "route approval conditions must pin the counterparty certificate identity");

        if (decision.Allowed)
        {
            var open = await findings.GetOpenAsync(request.RouteId, ct);
            if (open.Count > 0)
                decision = ControlDecision.Deny(Omega777Controls.AssuranceRouteCondition,
                    "reactivation refused: open assurance finding(s) " +
                    string.Join(", ", open.Select(f => $"{f.FailedCondition}@{f.EvidenceRef}")));
        }

        if (decision.Allowed)
        {
            await decisions.SaveAsync(request.Decision, ct);
            await routes.SaveAsync(new RouteActivation(
                request.RouteId, RouteState.Active, runtime.Environment, runtime.ReleaseDigest,
                request.Decision.DecisionId, request.Conditions, now, request.RequestedBy, null), ct);
        }

        await audit.RecordAsync(new Omega777AuditRecord(
            $"route-activation:{request.RouteId}", request.CorrelationId, request.Path, request.RouteId,
            decision.Allowed, decision.Allowed ? Omega777Controls.SupremeRouteActivation : decision.Control,
            decision.Reason, now, decision.Allowed ? null : "korenet-infrastructure-errors"), ct);
        return decision;
    }
}

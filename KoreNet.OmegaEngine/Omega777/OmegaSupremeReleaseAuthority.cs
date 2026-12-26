using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Mqsga;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// OmegaSupreme — scoped release authority. A route may be activated only
/// under a signed ScopedReleaseDecision: owner authorisation plus at least
/// RequiredIndependentApprovals MQSGA-independent approvals over the
/// commitment of {decisionId, verdict, releaseDigest, environment,
/// authorisedRoutes, validity}. The digest and environment must equal the
/// running release; the route must be listed. Verification is pure — the
/// verifier never trusts embedded claims without re-computing the commitment
/// and verifying every signature.
/// </summary>
public sealed record ScopedReleaseDecision(
    string DecisionId,
    string Verdict,                       // "Authorise" — anything else refuses
    string ReleaseDigest,
    string Environment,
    IReadOnlyList<string> AuthorisedRoutes,
    DateTimeOffset ValidFrom,
    DateTimeOffset ValidTo,
    string OwnerSignerIdentity,
    string OwnerSignature,
    IReadOnlyList<ReleaseApproval> Approvals);

public sealed record ReleaseApproval(
    string ApproverIdentity,
    string Signature);

public static class ScopedReleaseCommitment
{
    /// <summary>Canonical commitment over the decision's scoped fields.</summary>
    public static byte[] Compute(ScopedReleaseDecision d)
    {
        var canonical = JsonSerializer.Serialize(new
        {
            decisionId = d.DecisionId,
            verdict = d.Verdict,
            releaseDigest = d.ReleaseDigest,
            environment = d.Environment,
            authorisedRoutes = d.AuthorisedRoutes.Order(StringComparer.Ordinal),
            validFrom = d.ValidFrom.ToString("O"),
            validTo = d.ValidTo.ToString("O"),
        });
        return SHA256.HashData(Encoding.UTF8.GetBytes(canonical));
    }
}

public sealed record ReleaseVerification(bool Valid, string Reason);

/// <summary>Verifies scoped release decisions against the running release.</summary>
public sealed class ReleaseAuthorityVerifier
{
    private readonly Func<string, ISealSigner?> _signerFor;
    private readonly int _requiredIndependentApprovals;

    /// <param name="signerFor">Resolves the verification key for a signer
    /// identity. Null return means the identity has no registered key and its
    /// signature cannot verify — never treated as verified.</param>
    public ReleaseAuthorityVerifier(Func<string, ISealSigner?> signerFor, int requiredIndependentApprovals = 1)
    {
        _signerFor = signerFor;
        _requiredIndependentApprovals = requiredIndependentApprovals;
    }

    /// <summary>Single-key convenience: every identity verifies against the
    /// same signer (shared/HMAC deployments).</summary>
    public ReleaseAuthorityVerifier(ISealSigner verifier, int requiredIndependentApprovals = 1)
        : this(_ => verifier, requiredIndependentApprovals)
    {
    }

    private bool VerifyAs(string identity, byte[] commitment, string signature) =>
        _signerFor(identity)?.Verify(commitment, signature) == true;

    /// <summary>
    /// Verify a decision for use in <paramref name="runningEnvironment"/> with
    /// <paramref name="runningReleaseDigest"/>. Every check failure is a
    /// refusal naming the failed condition — never a silent pass.
    /// </summary>
    public ReleaseVerification Verify(
        ScopedReleaseDecision decision,
        string runningEnvironment,
        string runningReleaseDigest,
        DateTimeOffset now)
    {
        if (!string.Equals(decision.Verdict, "Authorise", StringComparison.OrdinalIgnoreCase))
            return new(false, $"verdict '{decision.Verdict}' — not an authorisation");
        if (!string.Equals(decision.ReleaseDigest, runningReleaseDigest, StringComparison.Ordinal))
            return new(false, "decision release digest does not equal the running release");
        if (!string.Equals(decision.Environment, runningEnvironment, StringComparison.Ordinal))
            return new(false, $"decision environment '{decision.Environment}' ≠ running '{runningEnvironment}'");
        if (now < decision.ValidFrom || now > decision.ValidTo)
            return new(false, "decision outside validity window");

        var commitment = ScopedReleaseCommitment.Compute(decision);

        if (!VerifyAs(decision.OwnerSignerIdentity, commitment, decision.OwnerSignature))
            return new(false, "owner signature does not verify over the decision commitment");

        var independent = decision.Approvals
            .Where(a => !string.Equals(a.ApproverIdentity, decision.OwnerSignerIdentity, StringComparison.OrdinalIgnoreCase))
            .Where(a => VerifyAs(a.ApproverIdentity, commitment, a.Signature))
            .Select(a => a.ApproverIdentity)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        if (independent.Count < _requiredIndependentApprovals)
            return new(false,
                $"independent verified approvals {independent.Count} below required {_requiredIndependentApprovals}");

        return new(true, $"decision {decision.DecisionId} verified — owner plus {independent.Count} independent approvals");
    }

    /// <summary>Route scope check — the route must be explicitly listed.</summary>
    public bool RouteInScope(ScopedReleaseDecision decision, string route) =>
        decision.AuthorisedRoutes.Contains(route, StringComparer.Ordinal);
}

/// <summary>
/// Route activation service: activates a route only under a verified scoped
/// release decision, and refuses reactivation while assurance findings are
/// open on the route (fail closed per OmegaAssurance).
/// </summary>
public sealed class RouteActivationService
{
    public interface IActivationStore
    {
        Task<bool> IsActiveAsync(string route, CancellationToken ct);
        Task ActivateAsync(string route, string decisionId, DateTimeOffset at, CancellationToken ct);
    }

    private readonly ReleaseAuthorityVerifier _verifier;
    private readonly IActivationStore _store;
    private readonly Func<string, CancellationToken, Task<bool>> _hasOpenFindings;
    private readonly string _environment;
    private readonly string _releaseDigest;

    public RouteActivationService(
        ReleaseAuthorityVerifier verifier,
        IActivationStore store,
        Func<string, CancellationToken, Task<bool>> hasOpenFindings,
        string environment,
        string releaseDigest)
    {
        _verifier = verifier;
        _store = store;
        _hasOpenFindings = hasOpenFindings;
        _environment = environment;
        _releaseDigest = releaseDigest;
    }

    public sealed record ActivationResult(bool Activated, string Reason);

    public async Task<ActivationResult> ActivateAsync(
        string route, ScopedReleaseDecision decision, DateTimeOffset now, CancellationToken ct = default)
    {
        var verification = _verifier.Verify(decision, _environment, _releaseDigest, now);
        if (!verification.Valid)
            return new(false, $"release decision refused: {verification.Reason}");
        if (!_verifier.RouteInScope(decision, route))
            return new(false, $"route '{route}' not listed in the decision's authorised routes");
        if (await _hasOpenFindings(route, ct))
            return new(false, $"route '{route}' has open assurance findings — reactivation refused");

        await _store.ActivateAsync(route, decision.DecisionId, now, ct);
        return new(true, $"route '{route}' activated under decision {decision.DecisionId}");
    }
}

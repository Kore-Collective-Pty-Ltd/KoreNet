namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω02 OmegaCelestial — global sovereign and institutional federation.
/// </summary>
/// <remarks>
/// Jurisdiction-aware policy enforcement (§4.2) and cross-domain trust (§4.3).
/// A federation request is admitted only when the institution is federated,
/// the action is permitted in the jurisdiction, data-residency constraints are
/// respected, and a signed mandate covers the action — delegated permissions
/// must be a strict subset of the granting mandate's scope. External records
/// are never assumed: a request without actual connectivity evidence is denied.
/// </remarks>
public sealed class OmegaCelestialService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-02", "OmegaCelestial",
        "Sovereign and institutional federation — jurisdictional policy and cross-domain trust",
        ["koreid", "institutional-mandates"], new Dictionary<string, string>
        {
            ["federation.v1"] = "policy-decision",
        });

    public sealed record JurisdictionPolicy(
        string Jurisdiction,
        IReadOnlyList<string> PermittedActions,
        IReadOnlyList<string> DataResidencyConstraints,
        bool RequiresSovereignApproval);

    public sealed record Mandate(
        string MandateId,
        string Grantor,
        string Grantee,
        IReadOnlyList<string> Scope,
        string SignatureRef);

    public sealed record FederationRequest(
        string InstitutionId,
        string Jurisdiction,
        string Action,
        string DataLocation,
        Mandate? PresentedMandate,
        bool ConnectivityEvidence,
        bool SovereignApprovalPresent = false);

    public enum Decision { Admit, Deny }
    public sealed record FederationDecision(Decision Decision, IReadOnlyList<string> Reasons);

    public FederationDecision Evaluate(
        FederationRequest request,
        IReadOnlyDictionary<string, JurisdictionPolicy> policies,
        IReadOnlySet<string> federatedInstitutions)
    {
        var reasons = new List<string>();

        if (!federatedInstitutions.Contains(request.InstitutionId))
            reasons.Add($"institution {request.InstitutionId} is not federated");

        if (!policies.TryGetValue(request.Jurisdiction, out var policy))
        {
            reasons.Add($"no jurisdictional policy for {request.Jurisdiction}");
        }
        else
        {
            if (!policy.PermittedActions.Contains(request.Action, StringComparer.Ordinal))
                reasons.Add($"action {request.Action} not permitted in {request.Jurisdiction}");
            if (policy.DataResidencyConstraints.Count > 0
                && !policy.DataResidencyConstraints.Contains(request.DataLocation, StringComparer.Ordinal))
                reasons.Add($"data location {request.DataLocation} violates residency constraints");
            if (policy.RequiresSovereignApproval && !request.SovereignApprovalPresent)
                reasons.Add($"sovereign approval required in {request.Jurisdiction}");
        }

        if (request.PresentedMandate is null)
        {
            reasons.Add("no mandate presented");
        }
        else
        {
            if (!string.Equals(request.PresentedMandate.Grantee, request.InstitutionId, StringComparison.Ordinal))
                reasons.Add("mandate grantee does not match requesting institution");
            if (!request.PresentedMandate.Scope.Contains(request.Action, StringComparer.Ordinal))
                reasons.Add($"mandate scope does not cover {request.Action}");
            if (string.IsNullOrWhiteSpace(request.PresentedMandate.SignatureRef))
                reasons.Add("mandate carries no signature reference");
        }

        if (!request.ConnectivityEvidence)
            reasons.Add("no connectivity evidence — external records cannot be assumed");

        return new FederationDecision(reasons.Count == 0 ? Decision.Admit : Decision.Deny, reasons);
    }

    /// <summary>
    /// §4.3 delegated authority: a delegation is valid only when the delegated
    /// permissions are a subset of the delegating mandate's scope and the chain
    /// is acyclic (an institution cannot gain authority it delegated away).
    /// </summary>
    public bool ValidDelegation(Mandate delegatingMandate, Mandate delegatedMandate) =>
        string.Equals(delegatedMandate.Grantor, delegatingMandate.Grantee, StringComparison.Ordinal)
        && !string.Equals(delegatedMandate.Grantee, delegatedMandate.Grantor, StringComparison.Ordinal)
        && !string.Equals(delegatedMandate.Grantee, delegatingMandate.Grantor, StringComparison.Ordinal)
        && delegatedMandate.Scope.Count > 0
        && delegatedMandate.Scope.All(s => delegatingMandate.Scope.Contains(s, StringComparer.Ordinal))
        && delegatedMandate.Scope.Distinct(StringComparer.Ordinal).Count()
            < delegatingMandate.Scope.Distinct(StringComparer.Ordinal).Count()
        && !string.IsNullOrWhiteSpace(delegatedMandate.SignatureRef);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var policies = new Dictionary<string, JurisdictionPolicy>
        {
            ["ZA"] = new("ZA", ["reconcile", "observe"], ["ZA", "EU"], true),
        };
        var federated = new HashSet<string>(StringComparer.Ordinal) { "fnb", "absa" };

        var admitted = Evaluate(
            new FederationRequest("fnb", "ZA", "reconcile", "ZA",
                new Mandate("m1", "sarb", "fnb", ["reconcile"], "sig://m1"),
                ConnectivityEvidence: true,
                SovereignApprovalPresent: true),
            policies, federated);

        var denied = Evaluate(
            new FederationRequest("unknown-bank", "ZA", "settle", "US", null, false),
            policies, federated);

        var delegation = ValidDelegation(
            new Mandate("m1", "sarb", "fnb", ["reconcile", "observe"], "sig://m1"),
            new Mandate("m2", "fnb", "ops-agent", ["reconcile"], "sig://m2"));

        var overreach = ValidDelegation(
            new Mandate("m1", "sarb", "fnb", ["reconcile"], "sig://m1"),
            new Mandate("m2", "fnb", "ops-agent", ["settle"], "sig://m2"));

        var operational = admitted.Decision == Decision.Admit
                          && denied.Decision == Decision.Deny
                          && denied.Reasons.Count >= 3
                          && delegation
                          && !overreach;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: federation decisions did not evaluate as specified" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["admit"] = admitted.Decision.ToString(),
                ["deny_reasons"] = denied.Reasons.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(denied.Reasons.Append(admitted.Decision.ToString()))));
    }
}

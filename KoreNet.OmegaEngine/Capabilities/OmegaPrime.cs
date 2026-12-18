namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω04 OmegaPrime — sovereign meta-orchestration.
/// </summary>
/// <remarks>
/// The five §6 operating modes are permission-gated: OBSERVE and ANALYSE are
/// ambient; REMEDIATE and ORCHESTRATE require an explicit approval reference;
/// ASSURE requires an independent auditor identity. OmegaPrime can never
/// authorise fund movement, ledger mutation or vault state change, and it
/// cannot grant itself authority it does not already hold — an authorisation
/// request that would widen the caller's permission set is refused, not
/// flagged.
/// </remarks>
public sealed class OmegaPrimeService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-04", "OmegaPrime",
        "Sovereign meta-orchestration — mode-gated operational intelligence",
        ["governance-gate", "approval-envelope"], new Dictionary<string, string>
        {
            ["modes.v1"] = "mode-authorization",
        });

    public enum Mode { Observe, Analyse, Remediate, Orchestrate, Assure }

    /// <summary>Action classes OmegaPrime may never authorise regardless of approvals.</summary>
    private static readonly IReadOnlySet<string> ForbiddenActions =
        new HashSet<string>(StringComparer.Ordinal)
        { "move_funds", "ledger_mutation", "vault_state_change", "override_external_institution", "grant_self_permission" };

    public sealed record ModeRequest(
        Mode Mode,
        string Action,
        string RequestingIdentity,
        IReadOnlyList<string> HeldPermissions,
        string? ApprovalRef,
        string? AssurerIdentity);

    public sealed record ModeAuthorization(bool Authorized, IReadOnlyList<string> Reasons);

    public ModeAuthorization Authorize(ModeRequest request)
    {
        var reasons = new List<string>();

        if (string.IsNullOrWhiteSpace(request.RequestingIdentity))
            reasons.Add("requesting identity is required");
        if (string.IsNullOrWhiteSpace(request.Action))
            reasons.Add("action is required");
        else if (ForbiddenActions.Contains(request.Action))
            reasons.Add($"action {request.Action} is outside OmegaPrime's authority");

        switch (request.Mode)
        {
            case Mode.Observe:
            case Mode.Analyse:
                break; // ambient modes — only the forbidden-action floor applies

            case Mode.Remediate:
            case Mode.Orchestrate:
                if (string.IsNullOrWhiteSpace(request.ApprovalRef))
                    reasons.Add($"{request.Mode} requires an explicit approval reference");
                if (!request.HeldPermissions.Contains("orchestrate", StringComparer.Ordinal))
                    reasons.Add("requesting identity lacks orchestrate permission");
                break;

            case Mode.Assure:
                if (string.IsNullOrWhiteSpace(request.AssurerIdentity))
                    reasons.Add("ASSURE requires an independent assurer identity");
                else if (string.Equals(request.AssurerIdentity, request.RequestingIdentity, StringComparison.OrdinalIgnoreCase))
                    reasons.Add("assurer must be independent of the requesting identity");
                break;
        }

        return new ModeAuthorization(reasons.Count == 0, reasons);
    }

    /// <summary>
    /// Dependency intelligence: orders orchestration steps so every step's
    /// dependencies precede it; cyclic orchestration is rejected.
    /// </summary>
    public IReadOnlyList<string>? Plan(IReadOnlyDictionary<string, IReadOnlyList<string>> steps)
    {
        var ordered = new List<string>();
        var done = new HashSet<string>(StringComparer.Ordinal);
        var remaining = steps.Keys.ToHashSet(StringComparer.Ordinal);
        while (remaining.Count > 0)
        {
            var ready = remaining.Where(s => steps[s].All(d => done.Contains(d))).ToList();
            if (ready.Count == 0) return null;
            foreach (var s in ready.Order(StringComparer.Ordinal)) { ordered.Add(s); remaining.Remove(s); done.Add(s); }
        }
        return ordered;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var ambient = Authorize(new ModeRequest(Mode.Observe, "read_dashboard", "ops-1", [], null, null));
        var unapproved = Authorize(new ModeRequest(Mode.Remediate, "restart_pod", "ops-1", ["orchestrate"], null, null));
        var approved = Authorize(new ModeRequest(Mode.Orchestrate, "restart_pod", "ops-1", ["orchestrate"], "APPR-123", null));
        var forbidden = Authorize(new ModeRequest(Mode.Orchestrate, "move_funds", "ops-1", ["orchestrate"], "APPR-123", null));
        var selfAssure = Authorize(new ModeRequest(Mode.Assure, "audit_run", "ops-1", [], null, "OPS-1"));

        var plan = Plan(new Dictionary<string, IReadOnlyList<string>>
        {
            ["verify"] = [], ["seal"] = ["verify"], ["anchor"] = ["seal"],
        });
        var cyclic = Plan(new Dictionary<string, IReadOnlyList<string>> { ["a"] = ["b"], ["b"] = ["a"] });

        var operational = ambient.Authorized
                          && !unapproved.Authorized
                          && approved.Authorized
                          && !forbidden.Authorized
                          && !selfAssure.Authorized
                          && plan is ["verify", "seal", "anchor"]
                          && cyclic is null;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: mode authorisation incorrect" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["denied"] = new[] { unapproved, forbidden, selfAssure }.Count(r => !r.Authorized).ToString(),
            },
            findings,
            OmegaProbeDigest.Of(
                [ambient.Authorized.ToString(), unapproved.Reasons.FirstOrDefault() ?? "",
                 forbidden.Reasons.FirstOrDefault() ?? "", selfAssure.Reasons.FirstOrDefault() ?? ""])));
    }
}

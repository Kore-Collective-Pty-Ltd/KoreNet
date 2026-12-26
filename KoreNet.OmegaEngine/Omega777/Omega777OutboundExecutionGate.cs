namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// Omega777 outbound execution gate — the single pre-transmission control
/// point every outbound instruction passes through, on every path (Api,
/// Operator, Scheduled, Retry, Recovery) and re-verified on EVERY
/// transmission, never cached. Composition, fail-closed in every clause:
///
///   1. Route must be activated and not assurance-suspended (OmegaAssurance)
///   2. Route must have no open assurance findings
///   3. A verified scoped release decision must list the route (OmegaSupreme)
///   4. The institution's current mandate must authorise the instruction
///      (OmegaSovereign) — including the atomic cumulative reservation
///
/// A refusal anywhere is a refusal overall, with the failing control named.
/// </summary>
public sealed class Omega777OutboundExecutionGate
{
    public sealed record GateVerdict(bool Authorised, string Reason, string? FailedControl);

    private readonly MandateEnforcer _mandate;
    private readonly ReleaseAuthorityVerifier _releaseVerifier;
    private readonly RouteAssuranceMonitor _assurance;
    private readonly IRouteFindingStore _findings;
    private readonly Func<string, ScopedReleaseDecision?> _releaseDecisionFor;
    private readonly Func<string, string?> _institutionForRoute;
    private readonly string _environment;
    private readonly string _releaseDigest;

    public Omega777OutboundExecutionGate(
        MandateEnforcer mandate,
        ReleaseAuthorityVerifier releaseVerifier,
        RouteAssuranceMonitor assurance,
        IRouteFindingStore findings,
        Func<string, ScopedReleaseDecision?> releaseDecisionFor,
        Func<string, string?> institutionForRoute,
        string environment,
        string releaseDigest)
    {
        _mandate = mandate;
        _releaseVerifier = releaseVerifier;
        _assurance = assurance;
        _findings = findings;
        _releaseDecisionFor = releaseDecisionFor;
        _institutionForRoute = institutionForRoute;
        _environment = environment;
        _releaseDigest = releaseDigest;
    }

    /// <summary>
    /// Authorise one outbound instruction for transmission. Re-verifies every
    /// control on every call — the result of a prior authorisation is never
    /// carried forward.
    /// </summary>
    public async Task<GateVerdict> AuthorizeAsync(
        OutboundInstruction instruction,
        IReadOnlyList<string> verifiedSigners,
        DateTimeOffset now,
        CancellationToken ct = default)
    {
        // 1–2. Assurance: suspended routes and routes with open findings refuse.
        if (_assurance.IsSuspended(instruction.Route))
            return new(false, $"route '{instruction.Route}' is assurance-suspended", "OmegaAssurance");

        var openFindings = await _findings.OpenFindingsAsync(instruction.Route, ct);
        if (openFindings.Count > 0)
            return new(false,
                $"route '{instruction.Route}' has {openFindings.Count} open assurance finding(s)",
                "OmegaAssurance");

        // 3. OmegaSupreme: a verified scoped release decision must list the route.
        var decision = _releaseDecisionFor(instruction.Route);
        if (decision is null)
            return new(false, $"no scoped release decision covers route '{instruction.Route}'", "OmegaSupreme");
        var verification = _releaseVerifier.Verify(decision, _environment, _releaseDigest, now);
        if (!verification.Valid)
            return new(false, $"release decision invalid: {verification.Reason}", "OmegaSupreme");
        if (!_releaseVerifier.RouteInScope(decision, instruction.Route))
            return new(false, $"route '{instruction.Route}' outside the decision's authorised routes", "OmegaSupreme");

        // 4. OmegaSovereign: the institution's current mandate must authorise.
        var institution = _institutionForRoute(instruction.Route);
        if (institution is null)
            return new(false, $"route '{instruction.Route}' resolves no institution — mandate evaluation impossible", "OmegaSovereign");
        var mandate = await _mandate.AuthorizeAsync(institution, instruction, verifiedSigners, now, ct);
        if (!mandate.Authorised)
            return new(false, mandate.Reason, "OmegaSovereign");

        return new(true,
            $"instruction {instruction.InstructionId} authorised on route '{instruction.Route}' " +
            $"(mandate + release decision {decision.DecisionId}, no open findings)", null);
    }
}

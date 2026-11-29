namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω18 OmegaAutogenesis — controlled autonomous engineering.
/// </summary>
/// <remarks>
/// Turns failed certification requirements into remediation proposals: each
/// proposal names the failed control, the missing component hypothesis and a
/// bounded action class. Proposals are generated, never executed — the
/// agent-execution boundary in AGENTS.md applies, so a proposal routes to an
/// authorised engineer or governed runbook rather than acting on itself.
/// </remarks>
public sealed class OmegaAutogenesisService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-18", "OmegaAutogenesis",
        "Controlled autonomous engineering — bounded remediation proposal generation",
        ["omega-remediation-queue", "runbook-executor"],
        new Dictionary<string, string> { ["remediation.v1"] = "work-item" });

    public enum ActionClass { ImplementComponent, AddTest, WireIntegration, EvidenceOnly }

    public sealed record RemediationProposal(
        string FailureRef,
        string Component,
        string RootCauseHypothesis,
        ActionClass Action,
        bool RequiresHumanApproval);

    /// <summary>
    /// Propose remediation for failed requirements. Every proposal requires
    /// human approval — there is no auto-execute path by design.
    /// </summary>
    public IReadOnlyList<RemediationProposal> Propose(
        IEnumerable<(string FailureRef, string Component)> failures)
    {
        return failures.Select(f => new RemediationProposal(
            f.FailureRef,
            f.Component,
            RootCause(f.FailureRef),
            Classify(f.FailureRef),
            RequiresHumanApproval: true)).ToList();
    }

    private static string RootCause(string failureRef) => failureRef switch
    {
        "C01" => "Required functionality absent — implementation gap, not a test gap",
        "C03" or "C04" => "Contract declared but no integration evidence — wiring or test gap",
        "C05" => "Schema or migration evidence absent — database dependency unmet",
        "C07" or "C08" => "Security control absent or unverified — control gap",
        "C13" or "C14" => "No deployment or runtime evidence — release gap",
        "C16" => "No independent audit — assurance dependency, not implementation",
        _ => "Component missing or defective — root cause requires investigation",
    };

    private static ActionClass Classify(string failureRef) => failureRef switch
    {
        "C01" => ActionClass.ImplementComponent,
        "C09" or "C10" or "C11" or "C12" => ActionClass.AddTest,
        "C03" or "C04" or "C05" or "C06" => ActionClass.WireIntegration,
        _ => ActionClass.EvidenceOnly,
    };

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var proposals = Propose(
        [
            ("C01", "missing-service"),
            ("C09", "functional-suite"),
            ("C16", "mqsga"),
        ]);

        var operational = proposals.Count == 3
                          && proposals.All(p => p.RequiresHumanApproval)
                          && proposals[0].Action == ActionClass.ImplementComponent
                          && proposals[1].Action == ActionClass.AddTest
                          && proposals[2].Action == ActionClass.EvidenceOnly
                          && proposals.All(p => !string.IsNullOrWhiteSpace(p.RootCauseHypothesis));

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["proposalsGenerated"] = proposals.Count.ToString(),
                ["autoExecutePaths"] = "0", // by contract, not by configuration
            },
            findings,
            OmegaProbeDigest.Of(proposals.Select(p => $"{p.FailureRef}:{p.Action}"))));
    }
}

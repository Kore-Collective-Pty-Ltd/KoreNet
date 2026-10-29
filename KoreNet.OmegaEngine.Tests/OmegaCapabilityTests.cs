using FluentAssertions;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Extensions;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// The capability services must actually compute: each probe is a
/// deterministic self-verification, and the domain methods are exercised on
/// adversarial inputs, not just happy paths.
/// </summary>
public class OmegaCapabilityTests
{
    private static IServiceProvider Registry()
    {
        var services = new ServiceCollection();
        services.AddOmegaCapabilities();
        return services.BuildServiceProvider();
    }

    [Fact]
    public void All_capability_services_are_registered()
    {
        var caps = Registry().GetServices<IOmegaCapabilityService>().ToList();
        caps.Select(c => c.Descriptor.CapabilityId).Should().BeEquivalentTo(
            ["OMEGA-01", "OMEGA-03", "OMEGA-06", "OMEGA-07", "OMEGA-09", "OMEGA-10",
             "OMEGA-11", "OMEGA-12", "OMEGA-13", "OMEGA-14", "OMEGA-15", "OMEGA-16",
             "OMEGA-17", "OMEGA-18", "OMEGA-19", "OMEGA-20"]);
    }

    [Fact]
    public async Task Every_capability_probe_executes_and_digests_its_evidence()
    {
        var caps = Registry().GetServices<IOmegaCapabilityService>().ToList();
        foreach (var cap in caps)
        {
            var probe = await cap.ProbeAsync();
            probe.EvidenceDigest.Should().HaveLength(64,
                $"{cap.Descriptor.CapabilityId} must commit its probe to a digest");
            probe.CapabilityId.Should().Be(cap.Descriptor.CapabilityId);
        }
    }

    [Fact]
    public void Unification_flags_duplicate_identities_and_alias_conflicts()
    {
        var view = new OmegaUnificationService().Unify(
        [
            ("OMEGA", "A", "x"), ("OMEGA", "A", "y"), ("ABIF", "B", "x"),
        ]);
        view.Conflicts.Should().HaveCountGreaterOrEqualTo(2);
    }

    [Fact]
    public void Convergence_reports_drift_missing_and_converged_separately()
    {
        var report = new OmegaConvergenceService().Converge(
            new Dictionary<string, string> { ["a"] = "1", ["b"] = "2" },
            new Dictionary<string, string> { ["a"] = "1", ["b"] = "9", ["c"] = "3" });

        report.ConvergedCount.Should().Be(1);
        report.Entries.Should().Contain(e => e.State == OmegaConvergenceService.EntryState.Drifted);
        report.Entries.Should().Contain(e => e.State == OmegaConvergenceService.EntryState.MissingDesired);
        report.FullyConverged.Should().BeFalse();
    }

    [Fact]
    public void Continuum_catches_temporal_regression()
    {
        var now = DateTimeOffset.UtcNow;
        var report = new OmegaContinuumService().Verify(
        [
            new("e1", 1, now.AddMinutes(-2)),
            new("e2", 2, now.AddMinutes(-5)),
        ], now, TimeSpan.FromMinutes(5));

        report.Monotonic.Should().BeFalse();
        report.Violations.Should().HaveCount(1);
    }

    [Fact]
    public void Nexus_detects_cycles_and_unresolved_dependencies()
    {
        var nodes = new List<OmegaCapabilityDescriptor>
        {
            new("A", "a", "s", ["B"], new Dictionary<string, string>()),
            new("B", "b", "s", ["A", "GHOST"], new Dictionary<string, string>()),
        };
        var report = new OmegaNexusService([]).Build(nodes);
        report.Cycles.Should().ContainSingle(c => c.Contains("A->B->A"));
        report.UnresolvedDependencies.Should().ContainSingle(u => u.EndsWith("GHOST"));
    }

    [Fact]
    public void Singularity_projects_worst_case_state()
    {
        var probe = (string id, bool ok) => new OmegaCapabilityProbe(
            id, ok, new Dictionary<string, string>(), [], new string('a', 64));
        var report = new OmegaSingularityService([]).Project(
            [probe("A", true), probe("B", false)]);
        report.State.Should().Be(OmegaSingularityService.UnifiedState.Failed);
        report.FailedCapabilities.Should().ContainSingle("B");
    }

    [Fact]
    public void Resonance_flags_conflicting_contract_versions()
    {
        var nodes = new List<OmegaCapabilityDescriptor>
        {
            new("A", "a", "s", [], new Dictionary<string, string> { ["c1"] = "v1" }),
            new("B", "b", "s", [], new Dictionary<string, string> { ["c1"] = "v2" }),
        };
        var report = new OmegaResonanceService([]).Check(nodes);
        report.Dissonances.Should().ContainSingle(d => d.Contains("c1"));
    }

    [Fact]
    public void Symmetry_rejects_unbalanced_journals()
    {
        var svc = new OmegaSymmetryService();
        svc.VerifyEntry(
        [
            new(1, OmegaSymmetryService.Side.Debit, 100m, "ZAR"),
            new(2, OmegaSymmetryService.Side.Credit, 100m, "ZAR"),
        ]).Should().BeEmpty();

        svc.VerifyEntry(
        [
            new(1, OmegaSymmetryService.Side.Debit, 100m, "ZAR"),
            new(2, OmegaSymmetryService.Side.Credit, 99m, "ZAR"),
        ]).Should().Contain(v => v.Rule == "BALANCED");
    }

    [Fact]
    public void Equilibrium_drags_index_on_open_breaks()
    {
        var now = DateTimeOffset.UtcNow;
        var report = new OmegaEquilibriumService().Assess(
            [new("B1", "BLOCKING", now.AddHours(-2), null)], now, TimeSpan.FromHours(24));
        report.StabilityIndex.Should().BeLessThan(1m);
        report.CriticalOpen.Should().Be(1);
    }

    [Fact]
    public void Eternity_flags_missing_retention_and_inside_horizon_expiry()
    {
        var now = DateTimeOffset.UtcNow;
        var report = new OmegaEternityService().Verify(
        [
            new("i1", null, null),
            new("i2", "R", now.AddDays(10)),
        ], now, TimeSpan.FromDays(90));

        report.MissingRetention.Should().ContainSingle("i1");
        report.ExpiringInsideHorizon.Should().ContainSingle(e => e.StartsWith("i2"));
        report.PostureHolds.Should().BeFalse();
    }

    [Fact]
    public void Synthesis_resolves_queries_to_the_capability_claiming_the_term()
    {
        var svc = new OmegaSynthesisService();
        var index = svc.Index(
        [
            new("A", "LedgerService", "financial ledger postings", ["ledger"], new Dictionary<string, string>()),
            new("B", "MeshNode", "network connectivity", ["mesh"], new Dictionary<string, string>()),
        ]);
        svc.Query(index, "ledger").Should().StartWith("A");
    }

    [Fact]
    public void OmegaFull_never_completes_on_health_alone_and_tracks_dependencies()
    {
        var report = new OmegaFullService().Evaluate(
        [
            new OmegaFullService.OmegaRequirement(
                "healthy-only", ["implementation"], ["health", "compile"], [], [], []),
            new OmegaFullService.OmegaRequirement(
                "evidenced", ["implementation", "test"], ["implementation", "test"], [], [], []),
            new OmegaFullService.OmegaRequirement(
                "dependent", ["implementation"], ["implementation"], ["healthy-only"], [], []),
        ]);

        report.Verdicts.Should().Contain(v =>
            v.RequirementId == "healthy-only" && v.Verdict == OmegaFullService.Verdict.NotImplemented);
        report.Verdicts.Should().Contain(v =>
            v.RequirementId == "evidenced" && v.Verdict == OmegaFullService.Verdict.VerifiedComplete);
        report.Verdicts.Should().Contain(v =>
            v.RequirementId == "dependent" && v.Verdict == OmegaFullService.Verdict.Partial);
        report.FullyComplete.Should().BeFalse();
    }

    [Fact]
    public void OmegaFull_reports_blocked_and_failed_separately()
    {
        var report = new OmegaFullService().Evaluate(
        [
            new OmegaFullService.OmegaRequirement(
                "blocked", ["implementation"], ["implementation"], [], ["legal-authority"], []),
            new OmegaFullService.OmegaRequirement(
                "failing", ["implementation"], ["implementation"], [], [], ["recon-mismatch"]),
        ]);

        report.Verdicts.Should().Contain(v => v.Verdict == OmegaFullService.Verdict.Blocked);
        report.Verdicts.Should().Contain(v => v.Verdict == OmegaFullService.Verdict.Failed);
    }

    [Fact]
    public void OmegaFinal_rejects_settlement_finality_without_external_evidence()
    {
        var verdict = new OmegaFinalService().Verify(new OmegaFinalService.FinalityClaim(
            "w1", "settlement",
            ["steps_completed", "outputs_verified", "originating_debit_confirmed"],
            ClaimsSettlementFinality: true, ClaimsAvailability: false));

        verdict.ClaimSupported.Should().BeFalse();
        verdict.SettlementFinal.Should().Be(OmegaFinalService.DimensionState.Unsatisfied);
        verdict.MissingEvidence.Should().Contain("settlement_system_finality");
        verdict.MissingEvidence.Should().Contain("beneficiary_credit_confirmed");
    }

    [Fact]
    public void OmegaFinal_keeps_workflow_completion_distinct_from_settlement_finality()
    {
        var verdict = new OmegaFinalService().Verify(new OmegaFinalService.FinalityClaim(
            "w2", "technical_workflow",
            ["steps_completed", "outputs_verified"],
            ClaimsSettlementFinality: false, ClaimsAvailability: false));

        verdict.ClaimSupported.Should().BeTrue();
        verdict.WorkflowComplete.Should().Be(OmegaFinalService.DimensionState.Satisfied);
        verdict.SettlementFinal.Should().Be(OmegaFinalService.DimensionState.NotApplicable,
            "a technical workflow is complete while no settlement dimension applies");
    }

    [Fact]
    public void Autogenesis_proposals_always_require_human_approval()
    {
        var proposals = new OmegaAutogenesisService().Propose(
            [("C01", "svc"), ("C09", "suite"), ("C16", "mqsga")]);
        proposals.Should().HaveCount(3);
        proposals.Should().OnlyContain(p => p.RequiresHumanApproval,
            "autogenesis proposes; it never self-executes");
        proposals.Select(p => p.Action).Should().Contain(
            OmegaAutogenesisService.ActionClass.ImplementComponent);
    }
}

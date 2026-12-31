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
        caps.Select(c => c.Descriptor.CapabilityId).Should().OnlyHaveUniqueItems();
        caps.Select(c => c.Descriptor.CapabilityId).Should().Contain(
            ["OMEGA-01", "OMEGA-02", "OMEGA-03", "OMEGA-04", "OMEGA-05", "OMEGA-06",
             "OMEGA-07", "OMEGA-08", "OMEGA-09", "OMEGA-10", "OMEGA-11", "OMEGA-12",
             "OMEGA-13", "OMEGA-14", "OMEGA-15", "OMEGA-16", "OMEGA-17", "OMEGA-18",
             "OMEGA-19", "OMEGA-20",
             "OMEGAAUTONOMY", "OMEGAINTELLIGENCE", "OMEGATRUST", "OMEGASECURITY",
             "OMEGAGOVERNANCE", "OMEGALEDGER", "OMEGASETTLEMENT", "OMEGALIQUIDITY",
             "OMEGAORCHESTRATION", "OMEGAASSURANCE",
             "OMEGA-21", "OMEGA-22", "OMEGA-23", "OMEGA-24", "OMEGA-25", "OMEGA-26",
             "OMEGA-27", "OMEGA-28", "OMEGA-29", "OMEGA-30",
             "OMEGA-31", "OMEGA-32", "OMEGA-33", "OMEGA-34", "OMEGA-35", "OMEGA-36",
             "OMEGA-37", "OMEGA-38", "OMEGA-39", "OMEGA-40",
             "OMEGA-41", "OMEGA-42", "OMEGA-43", "OMEGA-44", "OMEGA-45", "OMEGA-46",
             "OMEGA-47", "OMEGA-48", "OMEGA-49", "OMEGA-50",
             "OMEGA-A01", "OMEGA-A02", "OMEGA-A03", "OMEGA-A04", "OMEGA-A05",
             "OMEGA-A06", "OMEGA-A07", "OMEGA-A08", "OMEGA-A09", "OMEGA-A10",
             "OMEGA-A11", "OMEGA-A12", "OMEGA-A13", "OMEGA-A14", "OMEGA-A15",
             "OMEGA-A16", "OMEGA-A17",
             "OMEGA-SUPREME-TOTALITY", "OMEGA-111", "OMEGA-111-SENTINEL-SUPREME"]);
    }

    [Fact]
    public void Every_catalogue_entry_is_backed_by_its_own_registered_service()
    {
        var caps = Registry().GetServices<IOmegaCapabilityService>().ToList();
        var ids = caps.Select(c => c.Descriptor.CapabilityId).ToHashSet(StringComparer.Ordinal);
        foreach (var entry in KoreNet.OmegaEngine.EndState.OmegaCapabilityCatalogue.All())
        {
            entry.ImplementedBy.Should().Be(entry.CatalogueId,
                $"{entry.CatalogueId} must be backed by its own certifiable service, not a shared mapping");
            ids.Should().Contain(entry.ImplementedBy,
                $"{entry.CatalogueId} declares ImplementedBy={entry.ImplementedBy} but no such service is registered");
        }
    }

    [Fact]
    public async Task Every_capability_probe_self_verifies_operational()
    {
        var caps = Registry().GetServices<IOmegaCapabilityService>().ToList();
        foreach (var cap in caps)
        {
            var probe = await cap.ProbeAsync();
            probe.Operational.Should().BeTrue(
                $"{cap.Descriptor.CapabilityId} self-verification must pass: {string.Join("; ", probe.Findings)}");
        }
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
    public void Unification_flags_alias_colliding_with_registered_capability_id()
    {
        var view = new OmegaUnificationService().Unify(
        [
            ("OMEGA", "cap-a", "cap-b"),
            ("OMEGA", "cap-b", null),
        ]);

        view.Conflicts.Should().Contain(c => c.Contains("collides with a registered capability id"),
            "an alias that is itself a registered id makes identity resolution ambiguous");
    }

    [Fact]
    public void Unification_quarantines_disputed_ids_aliases_and_is_order_independent()
    {
        var registrations = new (string Scope, string CapabilityId, string? Alias)[]
        {
            ("A", "duplicate", "duplicate-alias"),
            ("B", "duplicate", "other-alias"),
            ("A", "safe-a", "shared"),
            ("B", "safe-b", "shared"),
            ("C", "safe-c", "safe-a"),
            ("D", "safe-d", "unique"),
        };
        var service = new OmegaUnificationService();
        var forward = service.Unify(registrations);
        var reverse = service.Unify(registrations.Reverse());
        forward.CapabilityIds.Should().Equal("safe-a", "safe-b", "safe-c", "safe-d");
        forward.Aliases.Should().ContainSingle().Which.Key.Should().Be("unique");
        forward.Aliases["unique"].Should().Be("safe-d");
        forward.Conflicts.Should().HaveCount(3);
        reverse.CapabilityIds.Should().Equal(forward.CapabilityIds);
        reverse.Aliases.Should().BeEquivalentTo(forward.Aliases);
        reverse.Conflicts.Should().Equal(forward.Conflicts);
    }

    [Fact]
    public void Convergence_rejects_blank_evidence_and_case_insensitive_identity_matching()
    {
        var service = new OmegaConvergenceService();
        var blank = service.Converge(
            new Dictionary<string, string> { ["a"] = " " },
            new Dictionary<string, string> { ["a"] = " " });
        blank.FullyConverged.Should().BeFalse();
        blank.Entries.Should().ContainSingle().Which.State.Should()
            .Be(OmegaConvergenceService.EntryState.InvalidEvidence);
        var mismatched = service.Converge(
            new Dictionary<string, string> { ["A"] = "d1" },
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["a"] = "d1" });
        mismatched.FullyConverged.Should().BeFalse();
        mismatched.Entries.Should().HaveCount(2);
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
    public void Transcendental_rejects_circular_assurance_and_detects_drift()
    {
        var svc = new OmegaTranscendentalService();
        var assessment = svc.Assess(
            new Dictionary<string, string> { ["a"] = "v2" },
            [new OmegaTranscendentalService.ComponentRecord("a", "cap", "i", "v1")]);
        assessment.Gaps.Should().Contain(g => g.Kind == "DRIFTED");

        svc.VerifyAssuranceChain(new Dictionary<string, IReadOnlyList<string>>
        {
            ["x"] = ["y"], ["y"] = ["x"],
        }).Should().NotBeEmpty("mutual support is circular reasoning");
    }

    [Fact]
    public void Celestial_denies_unfederated_and_scopeless_requests()
    {
        var svc = new OmegaCelestialService();
        var denied = svc.Evaluate(
            new OmegaCelestialService.FederationRequest("stranger", "ZA", "settle", "US", null, false),
            new Dictionary<string, OmegaCelestialService.JurisdictionPolicy>
            {
                ["ZA"] = new("ZA", ["reconcile"], ["ZA"], false),
            },
            new HashSet<string> { "fnb" });
        denied.Decision.Should().Be(OmegaCelestialService.Decision.Deny);
        denied.Reasons.Count.Should().BeGreaterThanOrEqualTo(3);
    }

    [Fact]
    public void Ultra_never_reports_unmeasured_improvement_and_rejects_cyclic_schedules()
    {
        var svc = new OmegaUltraService();
        svc.Assess([new OmegaUltraService.Metric("m", 10, null, true)])
            .Verdicts["m"].Should().Be(OmegaUltraService.MetricVerdict.Unmeasured);

        svc.Schedule(new Dictionary<string, IReadOnlyList<string>>
        {
            ["a"] = ["b"], ["b"] = ["a"],
        }).Should().BeNull();
    }

    [Fact]
    public void Prime_denies_unapproved_remediation_and_never_authorises_funds()
    {
        var svc = new OmegaPrimeService();
        svc.Authorize(new OmegaPrimeService.ModeRequest(
                OmegaPrimeService.Mode.Remediate, "restart_pod", "ops", ["orchestrate"], null, null))
            .Authorized.Should().BeFalse();

        svc.Authorize(new OmegaPrimeService.ModeRequest(
                OmegaPrimeService.Mode.Orchestrate, "move_funds", "ops", ["orchestrate"], "APPR-1", null))
            .Authorized.Should().BeFalse("OmegaPrime can never authorise fund movement");
    }

    [Theory]
    [InlineData("integrated", "deployed", "operator", true, "approval", null, true, true)]
    [InlineData("operational", "verified", "operator", true, "approval", "assurer", true, true)]
    [InlineData("verified", "certified", "operator", true, "approval", "assurer", true, true)]
    [InlineData("implemented", "certified", "operator", true, "approval", "assurer", true, false)]
    [InlineData("verified", "certified", "operator", true, "  ", "assurer", true, false)]
    [InlineData("verified", "certified", "operator", false, "approval", "assurer", true, false)]
    [InlineData("verified", "certified", "operator", true, "approval", "assurer", false, false)]
    [InlineData("operational", "verified", "operator", true, "approval", " OPERATOR ", true, false)]
    [InlineData("verified", "certified", "operator", true, "approval", null, true, false)]
    [InlineData("integrated", "deployed", " ", true, "approval", null, true, false)]
    public void InfinityPrime_evaluates_lifecycle_preflight(
        string from, string to, string requester, bool hasPermission, string? approval,
        string? assurer, bool validEvidence, bool expected)
    {
        var service = Registry().GetServices<IOmegaCapabilityService>().OfType<OmegaInfinityPrimeService>().Single();
        var request = new OmegaInfinityPrimeService.TransitionRequest(
            from, to, requester, hasPermission ? ["orchestrate"] : [], approval,
            new string(validEvidence ? 'a' : 'z', 64), assurer);

        service.AssessTransition(request).Eligible.Should().Be(expected);
    }

    [Fact]
    public void Omega777_blocks_anchor_without_settlement_final_truth()
    {
        var plan = new Omega777Service().Plan(new Omega777Service.OrchestrationContext(
            "e", "observed", false, false, false));
        plan.First(s => s.Stage == "ANCHOR").Eligible.Should().BeFalse();
        plan.First(s => s.Stage == "OBSERVE").Eligible.Should().BeTrue();
    }

    [Fact]
    public void Genesis_requires_full_preconditions_and_authority_for_activation()
    {
        var svc = new OmegaGenesisService();
        var report = svc.Assess(
            [new OmegaGenesisService.Precondition("p1", true, null)],
            [], [new OmegaGenesisService.ActivationComponent("a", [])]);
        report.Ready.Should().BeTrue();
        svc.MayActivate(report, null).Should().BeFalse("readiness is necessary, never sufficient");
        svc.MayActivate(report, "APPR-1").Should().BeTrue();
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

    // ---------- the probe runner feeding the certification registry ----------

    private sealed class ThrowingCapability : IOmegaCapabilityService
    {
        public OmegaCapabilityDescriptor Descriptor { get; } = new(
            "OMEGA-00", "Throwing", "test double", [], new Dictionary<string, string>());
        public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default) =>
            throw new InvalidOperationException("self-verification unavailable");
    }

    [Fact]
    public async Task The_runner_collects_all_probes_in_capability_order()
    {
        var caps = Registry().GetServices<IOmegaCapabilityService>().ToList();
        var probes = await OmegaProbeRunner.RunAllAsync(caps);

        probes.Should().HaveCount(caps.Count);
        probes.Select(p => p.CapabilityId).Should().BeInAscendingOrder();
        probes.Select(p => p.CapabilityId).Should().BeEquivalentTo(
            caps.Select(capability => capability.Descriptor.CapabilityId));
        probes.Should().OnlyContain(p => p.EvidenceDigest.Length == 64,
            "every probe must commit to a sha256 digest the registry can store");
    }

    [Fact]
    public async Task A_throwing_probe_is_reported_failed_never_silent()
    {
        var probes = await OmegaProbeRunner.RunAllAsync([new ThrowingCapability()]);

        var probe = probes.Should().ContainSingle().Which;
        probe.Operational.Should().BeFalse(
            "a capability that cannot self-verify must not appear healthy");
        probe.Findings.Should().ContainSingle(f => f.Contains("InvalidOperationException"));
        probe.EvidenceDigest.Should().HaveLength(64,
            "even a thrown probe commits to a digest — the finding is the evidence");
    }
}

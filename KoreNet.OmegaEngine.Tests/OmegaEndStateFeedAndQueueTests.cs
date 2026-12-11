using FluentAssertions;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Extensions;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// §6/§25: the probe feed converts measured self-verification into evidence,
/// the stores round-trip it with provenance, and the remediation queue orders
/// the worst truth first.
/// </summary>
public class OmegaEndStateFeedAndQueueTests
{
    private sealed class FakeCapability(string id, bool operational, string finding = "boom")
        : IOmegaCapabilityService
    {
        public OmegaCapabilityDescriptor Descriptor { get; } = new(
            id, id, "test double", [], new Dictionary<string, string>());

        public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default) =>
            Task.FromResult(new OmegaCapabilityProbe(
                id, operational, new Dictionary<string, string>(),
                operational ? [] : [finding],
                OmegaProbeDigest.Of([id, operational.ToString()])));
    }

    private static readonly OmegaProbeEvidenceFeed Feed = new();

    private static readonly IReadOnlyList<OmegaCatalogueEntry> SmallCatalogue =
    [
        new("OMEGA-10", "Nexus", OmegaTier.Omega20, "s", "OMEGA-10", [], []),
        new("REQ-LEDGER", "OmegaLedger", OmegaTier.Omega20, "s", "OMEGA-10", [], []),
        new("ORPHAN", "NoBacking", OmegaTier.Omega20, "s", null, [], []),
    ];

    [Fact]
    public async Task Passing_probe_earns_complete_only_for_the_canonical_entry()
    {
        var evidence = await Feed.CollectAsync(
            [new FakeCapability("OMEGA-10", true)], SmallCatalogue);

        evidence["OMEGA-10"].Implementation.Should().Be(OmegaImplementationStatus.Complete);
        evidence["OMEGA-10"].Acceptance.FunctionalityImplemented.Should().BeTrue();

        // A requirement mapped onto someone else's capability is partial —
        // the implementation is real but the requirement's scope is wider.
        evidence["REQ-LEDGER"].Implementation.Should().Be(OmegaImplementationStatus.Partial);

        // No backing capability -> no evidence -> stays Discovered.
        evidence.Should().NotContainKey("ORPHAN");
    }

    [Fact]
    public async Task Dependencies_satisfied_only_when_each_dependency_is_complete()
    {
        var catalogue = new List<OmegaCatalogueEntry>
        {
            new("DEP-A", "A", OmegaTier.Omega20, "s", "DEP-A", [], []),
            new("DEP-B", "B", OmegaTier.Omega20, "s", "DEP-B", [], ["DEP-A"]),
            new("DEP-C", "C", OmegaTier.Omega20, "s", "DEP-C", [], ["DEP-MISSING"]),
            new("DEP-D", "D", OmegaTier.Omega20, "s", "DEP-D", [], ["DEP-PARTIAL"]),
            new("DEP-PARTIAL", "P", OmegaTier.Omega20, "s", "DEP-A", [], []),
        };
        var evidence = await Feed.CollectAsync(
            [new FakeCapability("DEP-A", true), new FakeCapability("DEP-B", true),
             new FakeCapability("DEP-C", true), new FakeCapability("DEP-D", true)],
            catalogue);

        evidence["DEP-A"].Acceptance.DependenciesSatisfied.Should().BeTrue(
            "no dependencies -> vacuously satisfied");
        evidence["DEP-B"].Acceptance.DependenciesSatisfied.Should().BeTrue(
            "DEP-A is complete");
        evidence["DEP-C"].Acceptance.DependenciesSatisfied.Should().BeFalse(
            "DEP-MISSING has no measured evidence");
        evidence["DEP-D"].Acceptance.DependenciesSatisfied.Should().BeFalse(
            "DEP-PARTIAL is only partial");
    }

    [Fact]
    public async Task Probe_evidence_asserts_execution_not_production_health()
    {
        var evidence = await Feed.CollectAsync(
            [new FakeCapability("OMEGA-10", true)], SmallCatalogue);

        var acc = evidence["OMEGA-10"].Acceptance;
        acc.DeploymentConfirmed.Should().BeFalse();
        acc.MonitoringOperational.Should().BeFalse();
        acc.MqsgaRequirementsSatisfied.Should().BeFalse();
    }

    [Fact]
    public async Task Failing_probe_is_a_failure_finding_never_silence()
    {
        var evidence = await Feed.CollectAsync(
            [new FakeCapability("OMEGA-10", false, "self-check failed")], SmallCatalogue);

        evidence["OMEGA-10"].Implementation.Should().Be(OmegaImplementationStatus.None);
        evidence["OMEGA-10"].FailureFindings.Should().ContainSingle(f => f.Contains("self-check failed"));
    }

    [Fact]
    public async Task Probe_evidence_carries_provenance()
    {
        var evidence = await Feed.CollectAsync(
            [new FakeCapability("OMEGA-10", true)], SmallCatalogue);

        evidence["OMEGA-10"].Source.Should().StartWith("probe:OMEGA-10:");
    }

    [Fact]
    public async Task Feed_drives_real_ladder_movement_on_the_full_registry()
    {
        var services = new ServiceCollection();
        services.AddOmegaCapabilities();
        var caps = services.BuildServiceProvider().GetServices<IOmegaCapabilityService>().ToList();

        var evidence = await Feed.CollectAsync(caps, OmegaCapabilityCatalogue.All());
        var evaluator = new OmegaOmegaEvaluator();
        var report = evaluator.EvaluateAll(OmegaCapabilityCatalogue.All(), evidence);

        // Canonical entries backed by a passing probe attain Implemented —
        // measured, not asserted. Nothing reaches Certified: deployment,
        // monitoring, human admin and MQSGA evidence are not probes.
        report.Entries.Should().Contain(r =>
            r.CatalogueId == "OMEGA-01" && r.InternalAttainment == OmegaEndState.Implemented);
        report.CertifiedCount.Should().Be(0);
        report.Converged.Should().BeFalse();
    }

    [Fact]
    public async Task In_memory_store_round_trips_evidence_with_provenance()
    {
        var store = new InMemoryEndStateEvidenceStore();
        store.PersistenceMode.Should().Be("memory-session");

        var evidence = new OmegaEndStateEvidence(
            "OMEGA-01", true, OmegaImplementationStatus.Complete,
            OmegaAcceptance.None with { FunctionalityImplemented = true },
            ["blocker-1"], [], [])
        { Source = "operator:ben", SubmittedBy = "ben" };

        await store.SaveAsync(evidence);
        var loaded = await store.LoadAsync();

        loaded["OMEGA-01"].Should().BeEquivalentTo(evidence);
    }

    [Fact]
    public async Task Store_latest_submission_wins_per_entry()
    {
        var store = new InMemoryEndStateEvidenceStore();
        var older = new OmegaEndStateEvidence(
            "OMEGA-01", true, OmegaImplementationStatus.Partial, OmegaAcceptance.None, [], [], []);
        var newer = older with { Implementation = OmegaImplementationStatus.Complete };

        await store.SaveAsync(older);
        await store.SaveAsync(newer);

        var loaded = await store.LoadAsync();
        loaded.Should().ContainSingle();
        loaded["OMEGA-01"].Implementation.Should().Be(OmegaImplementationStatus.Complete);
    }

    [Fact]
    public void Remediation_queue_puts_failures_first_and_never_queues_certified()
    {
        var evaluator = new OmegaOmegaEvaluator();
        var full = new OmegaAcceptance(true, true, true, true, true, true, true, true, true, true, true, true);
        var entries = new List<OmegaCatalogueEntry>
        {
            new("A", "Failing", OmegaTier.Omega20, "s", null, ["mod-a"], []),
            new("B", "Done", OmegaTier.Omega20, "s", null, [], []),
            new("C", "Fresh", OmegaTier.Omega20, "s", null, [], []),
        };
        var evidence = new Dictionary<string, OmegaEndStateEvidence>
        {
            ["A"] = new("A", true, OmegaImplementationStatus.Complete, full, [], [], ["down"]),
            ["B"] = new("B", true, OmegaImplementationStatus.Complete, full, [], [], [])
            {
                Verification = OmegaEvidenceVerification.Verified,
                MqsgaAuditId = "audit-b",
            },
            // C: no evidence -> Discovered
        };

        var report = evaluator.EvaluateAll(entries, evidence);
        var queue = OmegaRemediationQueue.Build(report, entries);

        queue.Should().HaveCount(2, "certified entries leave the queue");
        queue[0].CatalogueId.Should().Be("A", "live failures confront first");
        queue[0].SuggestedActions.Should().Contain(a => a.Contains("root cause"));
        queue[1].CatalogueId.Should().Be("C");
        queue[1].SuggestedActions.Should().Contain(a => a.Contains("assess"));
        queue[0].DiscoveredImplementations.Should().ContainSingle("mod-a");
    }

    [Fact]
    public void Repo_feed_marks_partial_only_for_modules_that_exist()
    {
        var dir = Path.Combine(Path.GetTempPath(), "omega-repo-test-" + Guid.NewGuid().ToString("N")[..8]);
        Directory.CreateDirectory(Path.Combine(dir, "RealModule"));
        try
        {
            var catalogue = new List<OmegaCatalogueEntry>
            {
                new("A", "HasModules", OmegaTier.Omega20, "s", null, ["RealModule"], []),
                new("B", "Ghost", OmegaTier.Omega20, "s", null, ["NoSuchModule"], []),
                new("C", "None", OmegaTier.Omega20, "s", null, [], []),
            };
            var result = new OmegaRepoDiscoveryFeed().Collect(catalogue, dir);

            result.Evidence["A"].Implementation.Should().Be(OmegaImplementationStatus.Partial);
            result.Evidence["A"].Verification.Should().Be(OmegaEvidenceVerification.Verified);
            result.Evidence.Should().NotContainKey("B",
                "nothing found means nothing measured — stays Discovered");
            result.Evidence.Should().NotContainKey("C");
            result.MissingPaths.Should().ContainSingle(p => p.Contains("NoSuchModule"));
        }
        finally { Directory.Delete(dir, recursive: true); }
    }

    [Fact]
    public void Remediation_queue_maps_unmet_criteria_to_actions()
    {
        var evaluator = new OmegaOmegaEvaluator();
        var entries = new List<OmegaCatalogueEntry>
        {
            new("A", "Partial", OmegaTier.Omega20, "s", null, [], []),
        };
        var evidence = new Dictionary<string, OmegaEndStateEvidence>
        {
            ["A"] = new("A", true, OmegaImplementationStatus.Partial, OmegaAcceptance.None, [], [], []),
        };

        var queue = OmegaRemediationQueue.Build(evaluator.EvaluateAll(entries, evidence), entries);

        queue.Should().ContainSingle();
        queue[0].SuggestedActions.Should().Contain(a => a.Contains("partial implementation"));
    }
}

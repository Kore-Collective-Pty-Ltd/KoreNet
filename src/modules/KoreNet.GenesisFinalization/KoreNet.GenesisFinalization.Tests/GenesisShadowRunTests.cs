using FluentAssertions;
using KoreNet.GenesisFinalization.Core.Enums;
using Xunit;

namespace KoreNet.GenesisFinalization.Tests;

/// <summary>
/// Shadow-run proofs for gap G-P1-008: the Genesis chain must execute end to
/// end, persist section results, and fail closed where evidence is unreachable.
/// These tests run the real orchestrator + all 18 real executors against
/// in-memory stores — no database, no cluster, no live side effects.
/// </summary>
public sealed class GenesisShadowRunTests
{
    private static readonly Guid TenantId = Guid.Parse("11111111-2222-3333-4444-555555555555");

    [Fact]
    public async Task FullGenesis_WithReachableEvidence_PersistsRunAndAll18SectionResults()
    {
        var harness = new ShadowGenesisHarness(new FakeLedgerEvidence(FakeLedgerEvidence.Healthy()));

        var run = await harness.Orchestrator.ExecuteFullGenesisAsync(
            TenantId, "shadow-full-run-001");

        // The run itself is persisted.
        harness.Runs.Runs.Should().ContainSingle();
        run.Status.Should().Be(GenesisExecutionStatus.CompletedSuccess,
            "every section should complete when evidence is reachable and prerequisites are met");
        run.CompletedAt.Should().NotBeNull();

        // All 18 sections produced a persisted result row — the core G-P1-008 validation.
        var results = harness.SectionResults.Results.Where(r => r.RunId == run.Id).ToList();
        results.Should().HaveCount(18);
        results.Select(r => r.Section).Should().BeEquivalentTo(
            Enum.GetValues<GenesisSection>());
        results.Should().OnlyContain(r => r.Status == SectionStatus.Completed);
        run.CompletedSections.Should().Be(18);
        run.FailedSections.Should().Be(0);

        // STANLIB + section-1 entity work actually happened in the shadow store.
        harness.Institutions.Items.Should().Contain(i => i.InstitutionName == "STANLIB");
        harness.Signatories.Items.Should().NotBeEmpty();
        harness.Accounts.Items.Should().NotBeEmpty();
        harness.Vaults.Items.Should().NotBeEmpty();
        harness.Corridors.Items.Should().NotBeEmpty();
        harness.Toggles.Items.Should().NotBeEmpty();
        harness.MergeJobs.Items.Should().NotBeEmpty();
        harness.SyncEvents.Items.Should().NotBeEmpty();
        harness.Topology.Items.Should().NotBeEmpty();

        // Audit trail + final report were persisted.
        harness.Audit.Items.Should().NotBeEmpty();
        harness.Audit.Items.Should().Contain(e => e.Action == "GenesisExecutionCompleted");
        harness.Reports.Items.Should().NotBeEmpty();
    }

    [Fact]
    public async Task FullGenesis_WithUnreachableEvidence_FailsClosedAndSkipsRemainingSections()
    {
        // null evidence == ShadowLedgerEvidenceProvider could not reach
        // [fabric].[ShadowLedgerEntries]. Sections 13-15 must fail, and every
        // section after the first failure must be recorded as Skipped — never
        // silently counted as completed.
        var harness = new ShadowGenesisHarness(new FakeLedgerEvidence(evidence: null));

        var run = await harness.Orchestrator.ExecuteFullGenesisAsync(
            TenantId, "shadow-full-run-002");

        run.Status.Should().Be(GenesisExecutionStatus.CompletedWithExceptions);
        run.CompletedAt.Should().NotBeNull();

        var results = harness.SectionResults.Results.Where(r => r.RunId == run.Id)
            .OrderBy(r => r.Section).ToList();
        results.Should().HaveCount(18);

        var completed = results.Where(r => r.Status == SectionStatus.Completed).ToList();
        var failed = results.Where(r => r.Status == SectionStatus.Failed).ToList();
        var skipped = results.Where(r => r.Status == SectionStatus.Skipped).ToList();

        // Sections 1-12 complete; S13 fails closed on missing evidence;
        // S14-S18 are skipped — none of them may appear as Completed.
        completed.Select(r => r.Section).Should().BeEquivalentTo(
            Enumerable.Range(1, 12).Select(i => (GenesisSection)i));
        failed.Select(r => r.Section).Should().Equal(GenesisSection.GenesisLedgerReconciliation);
        skipped.Select(r => r.Section).Should().BeEquivalentTo(new[]
        {
            GenesisSection.GlobalLedgerMerge,
            GenesisSection.PermanentLedgerSync,
            GenesisSection.GlobalTopologyGraphUpdate,
            GenesisSection.ReadinessValidation,
            GenesisSection.FinalReport,
        });

        // Bypassed/skipped phases are counted separately from completed phases.
        run.CompletedSections.Should().Be(12);
        run.FailedSections.Should().Be(1);
        skipped.Should().OnlyContain(r => r.Status == SectionStatus.Skipped);

        // The failure is auditable: S13 records an explicit evidence-unavailable
        // audit entry (executors that return Failed do not throw, so the
        // orchestrator's "SectionFailed" entry is only written on exceptions).
        harness.Audit.Items.Should().Contain(e =>
            e.Action == "LedgerReconciliationEvidenceUnavailable"
            && e.Section == GenesisSection.GenesisLedgerReconciliation
            && !e.IsSuccessful);
    }

    [Fact]
    public async Task PartialGenesis_ExecutesOnlyRequestedSections()
    {
        var harness = new ShadowGenesisHarness(new FakeLedgerEvidence(FakeLedgerEvidence.Healthy()));
        var sections = new[]
        {
            GenesisSection.InstitutionRegistration,
            GenesisSection.VaultTopology,
        };

        var run = await harness.Orchestrator.ExecuteSectionsAsync(
            TenantId, "shadow-partial-run-001", sections);

        run.TotalSections.Should().Be(2);
        var results = harness.SectionResults.Results.Where(r => r.RunId == run.Id).ToList();
        results.Should().HaveCount(2);
        results.Select(r => r.Section).Should().BeEquivalentTo(sections);
        run.Status.Should().Be(GenesisExecutionStatus.CompletedSuccess);
    }

    [Fact]
    public async Task FullGenesis_IsIdempotent_OnSecondRun()
    {
        var harness = new ShadowGenesisHarness(new FakeLedgerEvidence(FakeLedgerEvidence.Healthy()));

        var first = await harness.Orchestrator.ExecuteFullGenesisAsync(TenantId, "shadow-run-a");
        var second = await harness.Orchestrator.ExecuteFullGenesisAsync(TenantId, "shadow-run-b");

        first.Id.Should().NotBe(second.Id);
        harness.Runs.Runs.Should().HaveCount(2);
        // STANLIB already exists on the second pass — S01 must not duplicate it.
        harness.Institutions.Items.Count(i => i.InstitutionName == "STANLIB").Should().Be(1);
        second.Status.Should().Be(GenesisExecutionStatus.CompletedSuccess);
    }
}

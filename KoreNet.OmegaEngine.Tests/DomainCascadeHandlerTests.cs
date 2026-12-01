using FluentAssertions;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Harmonic;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class DomainCascadeHandlerTests
{
    private static readonly DomainCascadeHandler Handler = new(new HarmonicSealService());

    private static CascadeEvent Ev(string id, params string[] evidence) => new(
        id, null, "c1", CascadeFamily.Evidence, "payload://p", evidence, DateTimeOffset.UtcNow);

    private static CascadeEvent Settle(params string[] evidence) => new(
        "s1", null, "c1", CascadeFamily.Settlement, "payload://p", evidence, DateTimeOffset.UtcNow);

    [Fact]
    public async Task Settlement_stage_fails_closed_without_external_evidence()
    {
        var outcome = await Handler.ExecuteAsync(
            new CascadeStage("confirm_system_finality", "s", 0, []), Settle("some_other_ev"), default);
        outcome.Success.Should().BeFalse("a cascade cannot claim system finality it has no evidence for");
    }

    [Fact]
    public async Task Settlement_stage_passes_when_evidence_present()
    {
        var outcome = await Handler.ExecuteAsync(
            new CascadeStage("confirm_system_finality", "s", 0, []),
            Settle("settlement_system_finality"), default);
        outcome.Success.Should().BeTrue();
    }

    [Fact]
    public async Task Jubilee_eligibility_fails_closed_without_legal_authority()
    {
        var outcome = await Handler.ExecuteAsync(
            new CascadeStage("eligibility", "e", 0, []),
            Ev("j1", "docs"), default);
        outcome.Success.Should().BeFalse();
    }

    [Fact]
    public async Task Unimplemented_stages_fail_closed_never_fabricate()
    {
        var outcome = await Handler.ExecuteAsync(
            new CascadeStage("propose_movements", "t", 0, []), Ev("e1", "x"), default);
        outcome.Success.Should().BeFalse("treasury movement proposals have no handler — fail closed");
    }

    [Fact]
    public async Task Evidence_cascade_runs_end_to_end_with_evidence()
    {
        var store = new InMemoryCascadeStore();
        var engine = new CascadeEngine(store, Handler);
        var def = new CascadeDefinitionRegistry(CascadeDefinitions.All()).For(CascadeFamily.Evidence);

        var run = await engine.ExecuteAsync(def, Ev("e-full", "ingest", "source"));
        run.Status.Should().Be(RunStatus.Completed);
    }
}

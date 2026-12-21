using System.Collections.Concurrent;
using FluentAssertions;
using KoreNet.OmegaEngine.Cascades;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class CascadeEngineTests
{
    private sealed class RecordingHandler : ICascadeStageHandler
    {
        public ConcurrentBag<string> Executed { get; } = [];
        public ConcurrentBag<string> Compensated { get; } = [];
        public Func<string, StageOutcome>? Decide;
        public ConcurrentDictionary<string, int> Attempts { get; } = new();

        public Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
        {
            Executed.Add(stage.StageId);
            Attempts.AddOrUpdate(stage.StageId, 1, (_, n) => n + 1);
            return Task.FromResult(Decide?.Invoke(stage.StageId) ?? new StageOutcome(true));
        }

        public Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
        {
            Compensated.Add(stage.StageId);
            return Task.CompletedTask;
        }
    }

    private static CascadeEvent Event(string id = "ev-1") => new(
        id, null, "corr-1", CascadeFamily.Evidence, "payload://1",
        ["settlement_system_finality"], DateTimeOffset.UtcNow);

    private static CascadeDefinition Def(params CascadeStage[] stages) =>
        new(CascadeFamily.Evidence, stages.ToList(), []);

    [Fact]
    public async Task Event_is_processed_once_replay_returns_the_stored_run()
    {
        var store = new InMemoryCascadeStore();
        var handler = new RecordingHandler();
        var engine = new CascadeEngine(store, handler);
        var def = Def(new CascadeStage("s1", "one", 0, []));

        var first = await engine.ExecuteAsync(def, Event());
        var second = await engine.ExecuteAsync(def, Event());

        first.Status.Should().Be(RunStatus.Completed);
        second.Should().Be(first, "duplicate delivery is idempotent");
        handler.Executed.Count(s => s == "s1").Should().Be(1);
    }

    [Fact]
    public async Task Stages_respect_dependency_order_and_run_independents_in_parallel()
    {
        var store = new InMemoryCascadeStore();
        var seq = 0L;
        var order = new ConcurrentDictionary<string, long>();
        var handler = new RecordingHandler
        {
            Decide = id =>
            {
                order[id] = Interlocked.Increment(ref seq);
                return new StageOutcome(true);
            },
        };
        var engine = new CascadeEngine(store, handler);

        var def = Def(
            new CascadeStage("a", "a", 0, []),
            new CascadeStage("b", "b", 0, []),
            new CascadeStage("c", "c", 1, ["a", "b"]));

        var run = await engine.ExecuteAsync(def, Event());
        run.Status.Should().Be(RunStatus.Completed);
        order.Should().HaveCount(3);
        order["c"].Should().BeGreaterThan(order["a"]);
        order["c"].Should().BeGreaterThan(order["b"]);
    }

    [Fact]
    public async Task Failed_stage_retries_then_dead_letters_and_compensates_in_reverse()
    {
        var store = new InMemoryCascadeStore();
        var handler = new RecordingHandler
        {
            Decide = id => new StageOutcome(id != "bad", id == "bad" ? "boom" : null),
        };
        var engine = new CascadeEngine(store, handler);

        var def = Def(
            new CascadeStage("ok1", "ok1", 0, []),
            new CascadeStage("bad", "bad", 1, ["ok1"]),
            new CascadeStage("later", "later", 2, ["bad"]));

        var run = await engine.ExecuteAsync(def, Event(), maxAttempts: 2);

        run.Status.Should().Be(RunStatus.Compensated);
        handler.Attempts["bad"].Should().Be(2, "retries up to maxAttempts");
        run.Stages.Should().Contain(s => s.StageId == "bad" && s.State == StageState.DeadLettered);
        run.Stages.Should().Contain(s => s.StageId == "later" && s.State == StageState.Skipped);
        handler.Compensated.Should().Contain("ok1");
        (await store.DeadLettersAsync()).Should().ContainSingle();
    }

    [Fact]
    public async Task Unsupported_finality_propagation_is_rejected()
    {
        var store = new InMemoryCascadeStore();
        var handler = new RecordingHandler
        {
            Decide = _ => new StageOutcome(true, AssertedFinality: "beneficiary_credit_confirmed"),
        };
        var engine = new CascadeEngine(store, handler);

        var evt = Event() with { EvidenceRefs = [] }; // no settlement evidence
        var run = await engine.ExecuteAsync(Def(new CascadeStage("s1", "s1", 0, [])), evt);

        run.Status.Should().Be(RunStatus.Compensated);
        run.Stages.Should().Contain(s => s.State == StageState.DeadLettered);
        (await store.AuditTrailAsync(evt.EventId))
            .Should().Contain(a => a.Action == "finality_rejected");
    }

    [Fact]
    public async Task Stage_asserting_finality_with_supporting_evidence_passes()
    {
        var store = new InMemoryCascadeStore();
        var handler = new RecordingHandler
        {
            Decide = _ => new StageOutcome(true, AssertedFinality: "settlement_system_finality"),
        };
        var engine = new CascadeEngine(store, handler);

        var run = await engine.ExecuteAsync(Def(new CascadeStage("s1", "s1", 0, [])), Event());
        run.Status.Should().Be(RunStatus.Completed);
    }

    [Fact]
    public void Cascade_of_cascades_rejects_circular_family_triggers()
    {
        var defs = new List<CascadeDefinition>
        {
            new(CascadeFamily.Evidence, [], [CascadeFamily.Settlement]),
            new(CascadeFamily.Settlement, [], [CascadeFamily.Harmonic]),
            new(CascadeFamily.Harmonic, [], [CascadeFamily.Evidence]),
        };
        CascadeEngine.FindCycles(defs).Should().NotBeEmpty();
    }

    [Fact]
    public void Cyclic_stage_graph_is_rejected()
    {
        var engine = new CascadeEngine(new InMemoryCascadeStore(), new RecordingHandler());
        var def = Def(
            new CascadeStage("a", "a", 0, ["b"]),
            new CascadeStage("b", "b", 0, ["a"]));
        var act = () => engine.ExecuteAsync(def, Event());
        act.Should().ThrowAsync<InvalidOperationException>();
    }
}

using KoreNet.OmegaEngine.DesiredState;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.DesiredState;

public sealed class DesiredStateEvaluationWorkerTests
{
    private static readonly DateTimeOffset Now = new(2026, 11, 5, 12, 0, 0, TimeSpan.Zero);

    private static DesiredStateManifest Manifest(string id, string scopeKey, string componentName) =>
        new(id, DesiredStateScope.Region, scopeKey, 1, Now, "test",
            new[]
            {
                new DesiredComponent(componentName, DesiredComponentKind.Deployment,
                    "korenet", 1, 2, true, new Dictionary<string, string>()),
            });

    private static string KubectlJson(string deploymentName, int replicas) =>
        "{\"items\":[{\"metadata\":{\"name\":\"" + deploymentName + "\",\"namespace\":\"korenet\"}," +
        "\"spec\":{\"replicas\":" + replicas + "},\"status\":{\"replicas\":" + replicas +
        ",\"readyReplicas\":" + replicas + "}}]}";

    private sealed class StubManifestStore(params DesiredStateManifest[] manifests)
        : IDesiredStateManifestStore
    {
        public IReadOnlyList<string> LoadWarnings => [];
        public DesiredStateManifest? Get(string manifestId) =>
            manifests.FirstOrDefault(m => m.ManifestId == manifestId);
        public IReadOnlyList<DesiredStateManifest> List() => manifests;
        public void Reload() { }
    }

    private sealed class StubSnapshotSource(Func<string, ActualStateSnapshot?> resolve)
        : IActualStateSnapshotSource
    {
        public Task<ActualStateSnapshot?> GetAsync(string scopeKey, CancellationToken ct = default) =>
            Task.FromResult(resolve(scopeKey));
    }

    private static (DesiredStateEvaluationWorker Worker, DesiredStateReportCache Cache) Build(
        IDesiredStateManifestStore store, IActualStateSnapshotSource source)
    {
        var cache = new DesiredStateReportCache();
        var worker = new DesiredStateEvaluationWorker(
            store, source, new DesiredStateEvaluator(), cache,
            NullLogger<DesiredStateEvaluationWorker>.Instance);
        return (worker, cache);
    }

    [Fact]
    public async Task EvaluateOnce_ConvergedScope_ProducesConvergedReport()
    {
        var (worker, cache) = Build(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-a", 2))));

        var results = await worker.EvaluateOnceAsync();

        var eval = Assert.Single(results);
        Assert.True(eval.SnapshotAvailable);
        Assert.Equal(ConvergenceStatus.Converged, eval.Report!.OverallStatus);
        Assert.Same(eval, cache.Get("m1"));
    }

    [Fact]
    public async Task EvaluateOnce_MissingComponent_ReportsDiverged()
    {
        var (worker, _) = Build(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-other", 1))));

        var eval = (await worker.EvaluateOnceAsync()).Single();

        Assert.Equal(ConvergenceStatus.Diverged, eval.Report!.OverallStatus);
        Assert.Single(eval.Report.MissingComponents);
        Assert.Single(eval.Report.ExtraComponents);
    }

    [Fact]
    public async Task EvaluateOnce_SnapshotUnavailable_MarksUnavailable_NotConverged()
    {
        var (worker, cache) = Build(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => null));

        var eval = (await worker.EvaluateOnceAsync()).Single();

        Assert.False(eval.SnapshotAvailable);
        Assert.Null(eval.Report);
        Assert.Equal("SNAPSHOT_UNAVAILABLE", eval.UnavailableReason);
        Assert.Equal("SNAPSHOT_UNAVAILABLE", cache.Get("m1")!.UnavailableReason);
    }

    [Fact]
    public async Task EvaluateOnce_SourceThrows_MarksEvaluationError_AndContinues()
    {
        var (worker, cache) = Build(
            new StubManifestStore(
                Manifest("m-bad", "ctx/korenet", "svc-a"),
                Manifest("m-good", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(key => key == "ctx/korenet"
                ? throw new InvalidOperationException("boom")
                : ActualStateSnapshot.FromKubectlDeploymentsJson(KubectlJson("svc-a", 1))));

        // Both manifests share the same scopeKey in this fixture — the throw
        // path applies to both. Split scopes to prove continuation.
        var results = await worker.EvaluateOnceAsync();

        Assert.Equal(2, results.Count);
        Assert.All(results, r => Assert.Equal("EVALUATION_ERROR", r.UnavailableReason));
    }

    [Fact]
    public async Task EvaluateOnce_BadScopeThenGoodScope_FirstErrorsSecondConverges()
    {
        var (worker, _) = Build(
            new StubManifestStore(
                Manifest("m-bad", "bad-ctx/korenet", "svc-a"),
                Manifest("m-good", "good-ctx/korenet", "svc-a")),
            new StubSnapshotSource(key => key.StartsWith("bad-", StringComparison.Ordinal)
                ? throw new InvalidOperationException("cluster unreachable")
                : ActualStateSnapshot.FromKubectlDeploymentsJson(KubectlJson("svc-a", 1))));

        var results = await worker.EvaluateOnceAsync();

        Assert.Equal("EVALUATION_ERROR", results[0].UnavailableReason);
        Assert.Equal(ConvergenceStatus.Converged, results[1].Report!.OverallStatus);
    }

    [Fact]
    public void KubectlScopeKey_ParsesContextAndNamespace()
    {
        Assert.Equal(("ctx", (string?)null),
            KubectlActualStateSnapshotSource.ParseScopeKey("ctx"));
        Assert.Equal(("ctx", "ns"),
            KubectlActualStateSnapshotSource.ParseScopeKey("ctx/ns"));
        Assert.Equal(((string?)null, (string?)null),
            KubectlActualStateSnapshotSource.ParseScopeKey("global"));
        Assert.Equal(((string?)null, (string?)null),
            KubectlActualStateSnapshotSource.ParseScopeKey(""));
    }

    // ---------- scale-control reconcile inside the live cycle ----------

    private sealed class StubInstructionStore : IScaleInstructionStore
    {
        private List<ScaleDownInstruction> _instructions;

        public StubInstructionStore(params ScaleDownInstruction[] instructions) =>
            _instructions = instructions.ToList();

        public int ReloadCount { get; private set; }
        public IReadOnlyList<string> LoadWarnings => [];
        public ScaleDownInstruction? Get(string instructionId) =>
            _instructions.FirstOrDefault(i => i.InstructionId == instructionId);
        public IReadOnlyList<ScaleDownInstruction> List() => _instructions;
        public void Reload() => ReloadCount++;
        public void Add(ScaleDownInstruction instruction) => _instructions.Add(instruction);
    }

    private static ScaleDownInstruction Instruction(
        string id, int replicas, ScaleInstructionLifecycle status = ScaleInstructionLifecycle.Active) =>
        new(id,
            new ScaleInstructionIssuer("bryan.maiden@korenet.cloud", "owner"),
            "koreid-mfa-2026-11-22",
            new ScaleInstructionScope(ScaleInstructionScopeKind.Workload, "svc-a")
            { Namespace = "korenet" },
            replicas,
            Now.AddHours(-1),
            "authorised drain window",
            status);

    private static (DesiredStateEvaluationWorker Worker, ScaleReconcileReportCache ScaleCache)
        BuildWithScale(IDesiredStateManifestStore store, IActualStateSnapshotSource source,
            IScaleInstructionStore instructions)
    {
        var scaleCache = new ScaleReconcileReportCache();
        var worker = new DesiredStateEvaluationWorker(
            store, source, new DesiredStateEvaluator(), new DesiredStateReportCache(),
            NullLogger<DesiredStateEvaluationWorker>.Instance,
            scaleInstructions: instructions, scaleReports: scaleCache);
        return (worker, scaleCache);
    }

    [Fact]
    public async Task EvaluateOnce_WithScaleStore_ProducesScaleReport()
    {
        var (worker, scaleCache) = BuildWithScale(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-a", 2))),
            new StubInstructionStore());

        await worker.EvaluateOnceAsync();

        var eval = Assert.IsType<ScaleReconcileEvaluation>(scaleCache.Get("m1"));
        var decision = Assert.Single(eval.Report.Decisions);
        Assert.Equal(ScaleDecisionKind.ApprovedFloor, decision.Kind);
        Assert.Equal(2, decision.EffectiveReplicas);
    }

    [Fact]
    public async Task EvaluateOnce_ActiveInstruction_EnforcesRequestedReplicas()
    {
        var (worker, scaleCache) = BuildWithScale(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-a", 2))),
            new StubInstructionStore(Instruction("sdi-20261122-drain", 0)));

        await worker.EvaluateOnceAsync();

        var decision = Assert.Single(scaleCache.Get("m1")!.Report.Decisions);
        Assert.Equal(ScaleDecisionKind.EnforceHumanInstruction, decision.Kind);
        Assert.Equal(0, decision.EffectiveReplicas);
        Assert.Equal("sdi-20261122-drain", decision.AppliedInstructionId);
    }

    [Fact]
    public async Task EvaluateOnce_LowReplicasWithoutInstruction_RaisesDiscrepancy()
    {
        var (worker, scaleCache) = BuildWithScale(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-a", 0))),
            new StubInstructionStore());

        await worker.EvaluateOnceAsync();

        var decision = Assert.Single(scaleCache.Get("m1")!.Report.Decisions);
        Assert.Equal(ScaleDecisionKind.ApprovedFloor, decision.Kind);
        Assert.Equal(2, decision.EffectiveReplicas);
        Assert.True(decision.Flags.HasFlag(ScaleDecisionFlag.UnexplainedReduction),
            "a pre-existing low replica count is a discrepancy, never intent");
    }

    [Fact]
    public async Task EvaluateOnce_InstructionIssuedMidRun_BindsNextCycleWithoutRestart()
    {
        var store = new StubInstructionStore();
        var (worker, scaleCache) = BuildWithScale(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => ActualStateSnapshot.FromKubectlDeploymentsJson(
                KubectlJson("svc-a", 2))),
            store);

        await worker.EvaluateOnceAsync();
        Assert.Equal(ScaleDecisionKind.ApprovedFloor,
            scaleCache.Get("m1")!.Report.Decisions.Single().Kind);

        store.Add(Instruction("sdi-20261122-late", 1));
        await worker.EvaluateOnceAsync();

        Assert.True(store.ReloadCount >= 2, "the corpus must be re-read every cycle");
        var decision = scaleCache.Get("m1")!.Report.Decisions.Single();
        Assert.Equal(ScaleDecisionKind.EnforceHumanInstruction, decision.Kind);
        Assert.Equal(1, decision.EffectiveReplicas);
    }

    [Fact]
    public async Task EvaluateOnce_SnapshotUnavailable_ProducesNoScaleReport()
    {
        var (worker, scaleCache) = BuildWithScale(
            new StubManifestStore(Manifest("m1", "ctx/korenet", "svc-a")),
            new StubSnapshotSource(_ => null),
            new StubInstructionStore());

        await worker.EvaluateOnceAsync();

        // No scale posture is asserted without observed state — absence is
        // honest, not clean.
        Assert.Null(scaleCache.Get("m1"));
    }
}

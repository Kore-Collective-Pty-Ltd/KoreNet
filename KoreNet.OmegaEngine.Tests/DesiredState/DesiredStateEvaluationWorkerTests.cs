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
}

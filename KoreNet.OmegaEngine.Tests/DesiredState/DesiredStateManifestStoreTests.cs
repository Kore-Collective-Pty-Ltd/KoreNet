using FluentAssertions;
using KoreNet.OmegaEngine.DesiredState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.DesiredState;

/// <summary>
/// The file-backed manifest store is the DSM's input boundary and must be
/// fail-closed: valid manifests load and evaluate, malformed files are
/// skipped with counted warnings, and nothing — missing directory, garbage
/// JSON, blank ids, duplicates — ever throws or fabricates a manifest.
/// </summary>
public sealed class DesiredStateManifestStoreTests : IDisposable
{
    private static readonly DateTimeOffset FixedInstant =
        new(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);

    private readonly string _directory =
        Path.Combine(Path.GetTempPath(), $"dsm-store-tests-{Guid.NewGuid():N}");

    public void Dispose()
    {
        if (Directory.Exists(_directory))
        {
            Directory.Delete(_directory, recursive: true);
        }
    }

    private string Write(string fileName, string json)
    {
        Directory.CreateDirectory(_directory);
        var path = Path.Combine(_directory, fileName);
        File.WriteAllText(path, json);
        return path;
    }

    private static string ManifestJson(
        string manifestId = "dsm-core",
        string scope = "Workload",
        string components = """
            [
              {
                "name": "settlement-api",
                "kind": "Deployment",
                "namespace": "korenet",
                "minReplicas": 1,
                "maxReplicas": 3,
                "required": true,
                "expectedImage": "reg/settlement:4.2",
                "metadata": { "label.app": "settlement-api" }
              }
            ]
            """) =>
        $$"""
        {
          "manifestId": "{{manifestId}}",
          "scope": "{{scope}}",
          "scopeKey": "core-workload",
          "version": 7,
          "issuedAtUtc": "2026-01-01T00:00:00+00:00",
          "issuedBy": "ops@korenet",
          "components": {{components}}
        }
        """;

    // ---------- loading ----------

    [Fact]
    public void Store_loads_valid_manifests_and_decodes_named_enums()
    {
        Write("core.json", ManifestJson());
        var store = new FileDesiredStateManifestStore(_directory);

        store.LoadWarnings.Should().BeEmpty();
        var manifest = store.List().Should().ContainSingle().Which;
        manifest.ManifestId.Should().Be("dsm-core");
        manifest.Scope.Should().Be(DesiredStateScope.Workload,
            "JsonStringEnumConverter must decode the enum name");
        manifest.Version.Should().Be(7);
        manifest.IssuedBy.Should().Be("ops@korenet");
        var component = manifest.Components.Should().ContainSingle().Which;
        component.Kind.Should().Be(DesiredComponentKind.Deployment);
        component.ExpectedImage.Should().Be("reg/settlement:4.2");
        component.Metadata.Should().ContainKey("label.app");

        store.Get("dsm-core").Should().BeSameAs(manifest);
        store.Get("no-such-manifest").Should().BeNull();
        store.Get("").Should().BeNull();
    }

    [Fact]
    public void Store_skips_malformed_files_and_counts_each_warning()
    {
        Write("good.json", ManifestJson("dsm-good"));
        Write("garbage.json", "this is { not json");
        Write("noid.json", ManifestJson().Replace("\"dsm-core\"", "null"));
        Write("shape.json", "[1, 2, 3]");
        Write("notjson.txt", "ignored — only *.json files are read");

        var store = new FileDesiredStateManifestStore(_directory);

        store.List().Should().ContainSingle(m => m.ManifestId == "dsm-good",
            "only the valid manifest may load");
        store.LoadWarnings.Should().HaveCount(3,
            "garbage JSON, a null manifestId and a non-object document are each accounted for");
        store.LoadWarnings.Should().OnlyContain(w => w.EndsWith("skipped"));
    }

    [Fact]
    public void Store_skips_duplicate_manifest_ids_first_file_wins()
    {
        Write("a-first.json", ManifestJson("dsm-dup"));
        Write("b-second.json", ManifestJson("dsm-dup").Replace("\"version\": 7", "\"version\": 9"));

        var store = new FileDesiredStateManifestStore(_directory);

        var manifest = store.List().Should().ContainSingle().Which;
        manifest.Version.Should().Be(7,
            "files load in ordinal name order so the first declaration wins deterministically");
        store.LoadWarnings.Should().ContainSingle(w => w.Contains("duplicate manifestId"));
    }

    [Fact]
    public void Store_reports_missing_directory_as_warning_not_exception()
    {
        var store = new FileDesiredStateManifestStore(_directory); // never created

        var act = () => store.List();

        act.Should().NotThrow();
        store.List().Should().BeEmpty();
        store.LoadWarnings.Should().ContainSingle(w => w.Contains("does not exist"));
    }

    [Fact]
    public void Store_caches_lazily_and_reload_picks_up_new_manifests()
    {
        Write("one.json", ManifestJson("dsm-one"));
        var store = new FileDesiredStateManifestStore(_directory);

        store.List().Should().ContainSingle();
        Write("two.json", ManifestJson("dsm-two"));

        store.List().Should().ContainSingle(
            "the cached snapshot does not rescan on every access");
        store.Reload();
        store.List().Should().HaveCount(2);
        store.Get("dsm-two").Should().NotBeNull();
    }

    [Fact]
    public void Store_throws_only_on_a_blank_directory_argument()
    {
        Action act = () => _ = new FileDesiredStateManifestStore(" ");

        act.Should().Throw<ArgumentException>();
    }

    // ---------- snapshot parse fail-closed through the evaluator ----------

    [Fact]
    public void Evaluate_against_unparseable_snapshot_is_incomplete_never_converged()
    {
        Write("core.json", ManifestJson());
        var store = new FileDesiredStateManifestStore(_directory);
        var manifest = store.Get("dsm-core")!;

        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(
            "not json at all", "aks-prod", FixedInstant);
        var report = new DesiredStateEvaluator().Evaluate(manifest, snapshot);

        snapshot.Components.Should().BeEmpty();
        snapshot.Warnings.Should().ContainSingle(w => w.Contains("not valid JSON"));
        report.OverallStatus.Should().Be(ConvergenceStatus.Incomplete,
            "a broken capture feed can never report convergence");
        report.Warnings.Should().NotBeEmpty();
    }

    [Fact]
    public void Evaluate_against_real_kubectl_output_reports_convergence()
    {
        Write("core.json", ManifestJson());
        var store = new FileDesiredStateManifestStore(_directory);
        var manifest = store.Get("dsm-core")!;

        const string kubectl = """
            {
              "items": [
                {
                  "metadata": {
                    "name": "settlement-api",
                    "namespace": "korenet",
                    "labels": { "app": "settlement-api" }
                  },
                  "spec": {
                    "replicas": 2,
                    "template": { "spec": { "containers": [ { "image": "reg/settlement:4.2" } ] } }
                  },
                  "status": { "readyReplicas": 2 }
                }
              ]
            }
            """;

        var report = new DesiredStateEvaluator().Evaluate(
            manifest,
            ActualStateSnapshot.FromKubectlDeploymentsJson(kubectl, "aks-prod", FixedInstant));

        report.OverallStatus.Should().Be(ConvergenceStatus.Converged);
        report.MissingComponents.Should().BeEmpty();
        report.DriftedComponents.Should().BeEmpty();
    }
}

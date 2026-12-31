using FluentAssertions;
using KoreNet.OmegaEngine.DesiredState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.DesiredState;

/// <summary>
/// The Desired State Manifest subsystem must actually compute: manifest
/// hashing is deterministic, kubectl parsing is fail-closed, and the
/// comparator distinguishes missing, extra, drifted and incomplete states —
/// none of it by assertion.
/// </summary>
public class DesiredStateTests
{
    private static readonly DateTimeOffset FixedInstant =
        new(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);

    private static DesiredComponent Component(
        string name,
        int min = 1,
        int max = 1,
        bool required = true,
        string? image = null,
        Dictionary<string, string>? metadata = null) =>
        new(name, DesiredComponentKind.Deployment, "korenet", min, max, required,
            metadata ?? new Dictionary<string, string>())
        {
            ExpectedImage = image,
        };

    private static DesiredStateManifest Manifest(params DesiredComponent[] components) =>
        new("dsm-test", DesiredStateScope.Workload, "test-workload", 1,
            FixedInstant, "test-issuer", components);

    private static ObservedComponent Observed(
        string name,
        int ready = 1,
        int desired = 1,
        string? image = null,
        Dictionary<string, string>? metadata = null) =>
        new(name, DesiredComponentKind.Deployment, "korenet", image,
            ready, desired, Present: true,
            metadata ?? new Dictionary<string, string>());

    private static ActualStateSnapshot Snapshot(params ObservedComponent[] components) =>
        new("snap-test", "test-cluster", FixedInstant, components, []);

    // ---------- manifest content hash ----------

    [Fact]
    public void Manifest_hash_is_deterministic_and_order_independent()
    {
        var a = Manifest(Component("alpha", image: "img:1"), Component("beta"));
        var b = Manifest(Component("beta"), Component("alpha", image: "img:1"));

        a.ComputeContentHash().Should().Be(b.ComputeContentHash(),
            "component declaration order must not change the manifest identity");
        a.ComputeContentHash().Should().HaveLength(64);
    }

    [Fact]
    public void Manifest_hash_changes_when_any_assertion_changes()
    {
        var baseline = Manifest(Component("alpha", image: "img:1"));
        var changed = Manifest(Component("alpha", image: "img:2"));
        var bumped = baseline with { Version = 2 };

        changed.ComputeContentHash().Should().NotBe(baseline.ComputeContentHash());
        bumped.ComputeContentHash().Should().NotBe(baseline.ComputeContentHash());
    }

    // ---------- kubectl json parsing ----------

    [Fact]
    public void Kubectl_parse_extracts_replicas_image_namespace_and_labels()
    {
        const string json = """
            {
              "apiVersion": "v1",
              "kind": "DeploymentList",
              "items": [
                {
                  "metadata": {
                    "name": "settlement-api",
                    "namespace": "korenet",
                    "labels": { "app": "settlement-api", "tier": "backend" }
                  },
                  "spec": {
                    "replicas": 3,
                    "template": {
                      "spec": { "containers": [ { "name": "api", "image": "reg/settlement:4.2" } ] }
                    }
                  },
                  "status": { "replicas": 3, "readyReplicas": 2 }
                }
              ]
            }
            """;

        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(
            json, "aks-prod", FixedInstant);

        snapshot.Warnings.Should().BeEmpty();
        var c = snapshot.Components.Should().ContainSingle().Which;
        c.Name.Should().Be("settlement-api");
        c.Namespace.Should().Be("korenet");
        c.Kind.Should().Be(DesiredComponentKind.Deployment);
        c.Image.Should().Be("reg/settlement:4.2");
        c.DesiredReplicas.Should().Be(3);
        c.ReadyReplicas.Should().Be(2);
        c.Metadata.Should().ContainKey("label.app").WhoseValue.Should().Be("settlement-api");
        snapshot.SnapshotId.Should().StartWith("snap-");
        snapshot.ClusterContext.Should().Be("aks-prod");
        snapshot.CapturedAtUtc.Should().Be(FixedInstant);
    }

    [Fact]
    public void Kubectl_parse_skips_malformed_items_and_counts_the_warning()
    {
        const string json = """
            {
              "items": [
                { "metadata": { "namespace": "korenet" } },
                {
                  "metadata": { "name": "good" },
                  "spec": { "replicas": "three" }
                },
                {
                  "metadata": { "name": "healthy-svc", "namespace": "korenet" },
                  "spec": { "replicas": 2, "template": { "spec": { "containers": [ { "image": "reg/h:1" } ] } } },
                  "status": { "readyReplicas": 2 }
                }
              ]
            }
            """;

        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(
            json, "aks-prod", FixedInstant);

        snapshot.Components.Should().ContainSingle(c => c.Name == "healthy-svc");
        snapshot.Warnings.Should().HaveCount(2,
            "the nameless item and the non-numeric replicas item are each accounted for");
        snapshot.Warnings.Should().OnlyContain(w => w.Contains("skipped"));
    }

    [Fact]
    public void Kubectl_parse_fails_closed_on_invalid_json_and_missing_items()
    {
        var garbage = ActualStateSnapshot.FromKubectlDeploymentsJson(
            "this is not json", "aks-prod", FixedInstant);
        var noItems = ActualStateSnapshot.FromKubectlDeploymentsJson(
            """{"kind": "DeploymentList"}""", "aks-prod", FixedInstant);

        garbage.Components.Should().BeEmpty();
        garbage.Warnings.Should().ContainSingle(w => w.Contains("not valid JSON"));
        noItems.Components.Should().BeEmpty();
        noItems.Warnings.Should().ContainSingle(w => w.Contains("items"));
    }

    [Fact]
    public void Kubectl_parse_applies_kubernetes_replica_defaults()
    {
        const string json = """
            {
              "items": [
                { "metadata": { "name": "defaulted" }, "spec": {}, "status": {} }
              ]
            }
            """;

        var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(json, "ctx", FixedInstant);
        var c = snapshot.Components.Should().ContainSingle().Which;
        c.Namespace.Should().Be("default");
        c.DesiredReplicas.Should().Be(1, "absent spec.replicas means the Kubernetes default");
        c.ReadyReplicas.Should().Be(0, "absent status.readyReplicas means none are ready");
    }

    // ---------- cronjob parsing ----------

    [Fact]
    public void CronJob_parse_maps_suspend_to_scale_and_reads_job_template_image()
    {
        const string json = """
            {
              "kind": "CronJobList",
              "items": [
                {
                  "metadata": {
                    "name": "umbrella-snapshotter",
                    "namespace": "korenet",
                    "labels": { "app": "snapshotter" }
                  },
                  "spec": {
                    "schedule": "*/15 * * * *",
                    "jobTemplate": {
                      "spec": {
                        "template": {
                          "spec": { "containers": [ { "name": "snapshotter", "image": "reg/snap:7" } ] }
                        }
                      }
                    }
                  },
                  "status": { "active": 1 }
                },
                {
                  "metadata": { "name": "suspended-job", "namespace": "korenet" },
                  "spec": { "suspend": true, "schedule": "0 0 * * *" },
                  "status": {}
                }
              ]
            }
            """;

        var snapshot = ActualStateSnapshot.FromKubectlCronJobsJson(
            json, "aks-prod", FixedInstant);

        snapshot.Warnings.Should().BeEmpty();
        snapshot.Components.Should().HaveCount(2);

        var active = snapshot.Components.Should().ContainSingle(c => c.Name == "umbrella-snapshotter").Which;
        active.Kind.Should().Be(DesiredComponentKind.CronJob);
        active.Namespace.Should().Be("korenet");
        active.Image.Should().Be("reg/snap:7");
        active.DesiredReplicas.Should().Be(1, "an unsuspended schedule is a live workload");
        active.ReadyReplicas.Should().Be(1);
        active.Metadata["cronjob.schedule"].Should().Be("*/15 * * * *");
        active.Metadata["cronjob.suspend"].Should().Be("false");
        active.Metadata["cronjob.active"].Should().Be("1");
        active.Metadata.Should().ContainKey("label.app");

        var suspended = snapshot.Components.Should().ContainSingle(c => c.Name == "suspended-job").Which;
        suspended.DesiredReplicas.Should().Be(0, "spec.suspend is the CronJob scale-down fact");
        suspended.ReadyReplicas.Should().Be(0);
        suspended.Metadata["cronjob.suspend"].Should().Be("true");
    }

    [Fact]
    public void CronJob_parse_fails_closed_on_invalid_json()
    {
        var garbage = ActualStateSnapshot.FromKubectlCronJobsJson(
            "not json", "ctx", FixedInstant);
        garbage.Components.Should().BeEmpty();
        garbage.Warnings.Should().ContainSingle(w => w.Contains("not valid JSON"));
    }

    [Fact]
    public void Snapshot_merge_unions_components_and_warnings_and_recomputes_id()
    {
        var deployments = ActualStateSnapshot.FromKubectlDeploymentsJson("""
            { "items": [ { "metadata": { "name": "api", "namespace": "korenet" }, "spec": { "replicas": 2 } } ] }
            """, "ctx", FixedInstant);
        var cronJobs = ActualStateSnapshot.FromKubectlCronJobsJson("""
            { "items": [ { "metadata": { "name": "snap", "namespace": "korenet" }, "spec": { "schedule": "*/5 * * * *" } } ] }
            """, "ctx", FixedInstant);

        var merged = ActualStateSnapshot.Merge(deployments, cronJobs);

        merged.Components.Should().HaveCount(2);
        merged.Components.Should().Contain(c => c.Kind == DesiredComponentKind.Deployment);
        merged.Components.Should().Contain(c => c.Kind == DesiredComponentKind.CronJob);
        merged.SnapshotId.Should().NotBe(deployments.SnapshotId)
            .And.NotBe(cronJobs.SnapshotId);
        merged.CapturedAtUtc.Should().Be(FixedInstant);

        ActualStateSnapshot.Merge(deployments, null).Should().BeSameAs(deployments);
    }

    // ---------- comparator ----------

    [Fact]
    public void Comparator_reports_converged_when_desired_matches_actual()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("svc", min: 1, max: 3, image: "img:1",
                metadata: new Dictionary<string, string> { ["label.app"] = "svc" })),
            Snapshot(Observed("svc", ready: 2, desired: 2, image: "img:1",
                metadata: new Dictionary<string, string> { ["label.app"] = "svc" })));

        report.OverallStatus.Should().Be(ConvergenceStatus.Converged);
        report.MissingComponents.Should().BeEmpty();
        report.DriftedComponents.Should().BeEmpty();
        report.Summary.DesiredCount.Should().Be(1);
    }

    [Fact]
    public void Comparator_reports_missing_required_component_as_diverged()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("gone", required: true), Component("present")),
            Snapshot(Observed("present")));

        report.OverallStatus.Should().Be(ConvergenceStatus.Diverged);
        report.MissingComponents.Should().ContainSingle(m => m.Desired.Name == "gone");
    }

    [Fact]
    public void Comparator_tolerates_absent_optional_component()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("optional", required: false), Component("present")),
            Snapshot(Observed("present")));

        report.OverallStatus.Should().Be(ConvergenceStatus.Converged,
            "a non-required component's absence is declared, not drift");
        report.MissingComponents.Should().ContainSingle(m => m.Desired.Name == "optional");
    }

    [Fact]
    public void Comparator_reports_extras_informationally_unless_strict()
    {
        var manifest = Manifest(Component("declared"));
        var snapshot = Snapshot(Observed("declared"), Observed("undeclared"));

        var lenient = DesiredStateComparator.Compare(manifest, snapshot);
        var strict = DesiredStateComparator.Compare(manifest, snapshot, strict: true);

        lenient.OverallStatus.Should().Be(ConvergenceStatus.Converged);
        lenient.ExtraComponents.Should().ContainSingle(e => e.Observed.Name == "undeclared");
        strict.OverallStatus.Should().Be(ConvergenceStatus.Diverged,
            "strict mode treats undeclared workloads as divergence");
    }

    [Fact]
    public void Comparator_detects_image_replica_and_metadata_drift()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("svc", min: 2, max: 4, image: "img:1",
                metadata: new Dictionary<string, string> { ["label.tier"] = "backend" })),
            Snapshot(Observed("svc", ready: 1, desired: 1, image: "img:2")));

        report.OverallStatus.Should().Be(ConvergenceStatus.Diverged);
        var drift = report.DriftedComponents.Should().ContainSingle().Which;
        drift.Differences.Should().Contain(d => d.StartsWith("image:"));
        drift.Differences.Should().Contain(d => d.Contains("below minimum"));
        drift.Differences.Should().Contain(d => d.StartsWith("missing metadata key 'label.tier'"));
    }

    [Fact]
    public void Comparator_flags_replicas_above_maximum_and_partial_readiness()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("svc", min: 1, max: 2)),
            Snapshot(Observed("svc", ready: 3, desired: 5)));

        var drift = report.DriftedComponents.Should().ContainSingle().Which;
        drift.Differences.Should().Contain(d => d.Contains("above maximum"));
        drift.Differences.Should().Contain(d => d.Contains("behind desired"));
    }

    [Fact]
    public void Comparator_reports_incomplete_when_snapshot_is_empty()
    {
        var report = DesiredStateComparator.Compare(
            Manifest(Component("svc")),
            Snapshot());

        report.OverallStatus.Should().Be(ConvergenceStatus.Incomplete,
            "an empty capture is a broken feed, never convergence");
    }

    [Fact]
    public void Comparator_is_deterministic_for_identical_inputs()
    {
        var manifest = Manifest(Component("b"), Component("a", image: "img:1"));
        var snapshot = Snapshot(Observed("a", image: "img:2"), Observed("x"));

        var first = DesiredStateComparator.Compare(manifest, snapshot);
        var second = DesiredStateComparator.Compare(manifest, snapshot);

        first.Should().BeEquivalentTo(second);
    }

    [Fact]
    public void Comparator_matches_on_kind_namespace_and_name_triple()
    {
        // Same name, different namespace — must be treated as missing, not matched.
        var manifest = Manifest(Component("svc"));
        var observed = Observed("svc") with { Namespace = "other" };

        var report = DesiredStateComparator.Compare(manifest, Snapshot(observed));

        report.MissingComponents.Should().ContainSingle(m => m.Desired.Name == "svc");
        report.ExtraComponents.Should().ContainSingle(e => e.Observed.Namespace == "other");
    }

    // ---------- evaluator probe ----------

    [Fact]
    public async Task Evaluator_probe_self_verifies_against_planted_divergence()
    {
        var evaluator = new DesiredStateEvaluator();

        var probe = await evaluator.ProbeAsync();

        probe.CapabilityId.Should().Be("desired-state-manifest",
            "the DSM must answer under the dependency id Ω01/Ω07 declare");
        probe.Operational.Should().BeTrue(
            "the comparator must catch the planted missing, drifted and extra components");
        probe.Findings.Should().BeEmpty();
        probe.EvidenceDigest.Should().HaveLength(64);
        probe.DataPoints["status"].Should().Be("Diverged");
    }

    [Fact]
    public async Task Evaluator_evaluate_matches_direct_comparator_output()
    {
        var evaluator = new DesiredStateEvaluator();
        var manifest = Manifest(Component("svc", image: "img:1"));
        var snapshot = Snapshot(Observed("svc", image: "img:1"));

        var viaEvaluator = await Task.FromResult(evaluator.Evaluate(manifest, snapshot));
        var direct = DesiredStateComparator.Compare(manifest, snapshot);

        viaEvaluator.Should().BeEquivalentTo(direct);
        viaEvaluator.OverallStatus.Should().Be(ConvergenceStatus.Converged);
    }
    [Fact]
    public void Duplicate_observations_never_converge_regardless_of_order()
    {
        var manifest = Manifest(Component("svc", image: "good"));
        var first = Observed("svc", image: "good");
        var second = Observed("svc", image: "bad");
        var a = DesiredStateComparator.Compare(manifest, Snapshot(first, second));
        var b = DesiredStateComparator.Compare(manifest, Snapshot(second, first));
        a.OverallStatus.Should().Be(ConvergenceStatus.Diverged);
        b.OverallStatus.Should().Be(ConvergenceStatus.Diverged);
        a.Warnings.Should().ContainSingle(w => w.Contains("all claims quarantined"));
        b.Warnings.Should().Equal(a.Warnings);
    }

    [Fact]
    public void Duplicate_declarations_and_partial_captures_cannot_certify_convergence()
    {
        var duplicate = DesiredStateComparator.Compare(
            Manifest(Component("svc"), Component("svc")), Snapshot(Observed("svc")));
        duplicate.OverallStatus.Should().Be(ConvergenceStatus.Diverged);
        duplicate.Warnings.Should().ContainSingle(w => w.Contains("duplicate desired"));
        var partial = Snapshot(Observed("svc")) with { Warnings = ["malformed item skipped"] };
        DesiredStateComparator.Compare(Manifest(Component("svc")), partial)
            .OverallStatus.Should().Be(ConvergenceStatus.Incomplete);
    }

    [Fact]
    public void Cross_cluster_merge_cannot_launder_observations()
    {
        var primary = Snapshot(Observed("svc"));
        var other = Snapshot(Observed("other")) with { ClusterContext = "other-cluster" };
        var merged = ActualStateSnapshot.Merge(primary, other);
        merged.Components.Should().BeEmpty();
        merged.Warnings.Should().Contain(w => w.Contains("merge refused"));
        DesiredStateComparator.Compare(Manifest(Component("svc")), merged)
            .OverallStatus.Should().Be(ConvergenceStatus.Incomplete);
    }

    [Fact]
    public void Snapshot_identity_binds_metadata_and_is_order_independent()
    {
        const string a = """
            {"items":[{"metadata":{"name":"x","labels":{"app":"good"}}},{"metadata":{"name":"y"}}]}
            """;
        const string b = """
            {"items":[{"metadata":{"name":"y"}},{"metadata":{"name":"x","labels":{"app":"good"}}}]}
            """;
        var first = ActualStateSnapshot.FromKubectlDeploymentsJson(a, "ctx", FixedInstant);
        var reversed = ActualStateSnapshot.FromKubectlDeploymentsJson(b, "ctx", FixedInstant);
        var changed = ActualStateSnapshot.FromKubectlDeploymentsJson(
            a.Replace("good", "bad"), "ctx", FixedInstant);
        first.SnapshotId.Should().Be(reversed.SnapshotId);
        first.SnapshotId.Should().NotBe(changed.SnapshotId);
    }

}

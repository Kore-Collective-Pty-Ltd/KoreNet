using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// One component observed in actual state. <see cref="Present"/> distinguishes
/// "the API listed this object" from a tombstone the parser emitted for a
/// deleted-but-still-reported object; only present components can satisfy a
/// desired assertion. <see cref="Metadata"/> carries observed facts (labels,
/// container count) the comparator can check required keys against.
/// </summary>
public sealed record ObservedComponent(
    string Name,
    DesiredComponentKind Kind,
    string Namespace,
    string? Image,
    int ReadyReplicas,
    int DesiredReplicas,
    bool Present,
    IReadOnlyDictionary<string, string> Metadata);

/// <summary>
/// A point-in-time capture of actual state — the observed half of Ω07
/// OmegaConvergence. Snapshots are evidence: they carry where
/// (<see cref="ClusterContext"/>) and when (<see cref="CapturedAtUtc"/>) they
/// were taken, and every item the parser had to skip is accounted for in
/// <see cref="Warnings"/> so a partial capture cannot masquerade as a clean
/// one.
/// </summary>
public sealed record ActualStateSnapshot(
    string SnapshotId,
    string ClusterContext,
    DateTimeOffset CapturedAtUtc,
    IReadOnlyList<ObservedComponent> Components,
    IReadOnlyList<string> Warnings)
{
    /// <summary>
    /// Parse <c>kubectl get deploy -o json</c> output into a snapshot of
    /// <see cref="DesiredComponentKind.Deployment"/> observations.
    /// </summary>
    /// <remarks>
    /// Fail-closed throughout: a document that is not valid JSON produces an
    /// empty snapshot with a warning (which the comparator reports as
    /// Incomplete, never Converged), and every malformed item is skipped with
    /// a counted warning rather than guessed at. Field defaults follow
    /// Kubernetes semantics — an absent <c>spec.replicas</c> is one replica,
    /// an absent <c>status.readyReplicas</c> is zero.
    /// </remarks>
    /// <param name="json">Raw <c>kubectl get deploy -o json</c> output.</param>
    /// <param name="clusterContext">The kube-context the capture came from.</param>
    /// <param name="capturedAtUtc">Capture instant; defaults to now. Pass an
    /// explicit value in tests so snapshots remain deterministic.</param>
    public static ActualStateSnapshot FromKubectlDeploymentsJson(
        string json,
        string clusterContext = "unknown",
        DateTimeOffset? capturedAtUtc = null)
    {
        var captured = capturedAtUtc ?? DateTimeOffset.UtcNow;
        var warnings = new List<string>();
        var components = new List<ObservedComponent>();

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json);
        }
        catch (JsonException ex)
        {
            return Empty(clusterContext, captured,
                [$"kubectl output is not valid JSON ({ex.Message}); snapshot is empty by fail-closed rule"]);
        }

        using (document)
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object
                || !document.RootElement.TryGetProperty("items", out var items)
                || items.ValueKind != JsonValueKind.Array)
            {
                return Empty(clusterContext, captured,
                    ["kubectl output has no top-level 'items' array; snapshot is empty by fail-closed rule"]);
            }

            var index = 0;
            foreach (var item in items.EnumerateArray())
            {
                if (TryParseDeployment(item, index, warnings) is { } observed)
                {
                    components.Add(observed);
                }
                index++;
            }
        }

        return new ActualStateSnapshot(
            ComputeSnapshotId(clusterContext, captured, components, warnings),
            clusterContext, captured, components, warnings);
    }

    /// <summary>
    /// Parse <c>kubectl get cronjobs -o json</c> output into
    /// <see cref="DesiredComponentKind.CronJob"/> observations.
    /// </summary>
    /// <remarks>
    /// CronJobs carry no <c>spec.replicas</c>: the scale fact is
    /// <c>spec.suspend</c>. An unsuspended schedule is desired=1/ready=1 —
    /// the workload exists and will run; a suspended one is desired=0, which
    /// the comparator flags against any positive MinReplicas exactly like a
    /// scaled-down Deployment. The live job count
    /// (<c>status.active</c>) is recorded as <c>cronjob.active</c> metadata
    /// so reports keep the fact without counterfeiting readiness.
    /// </remarks>
    public static ActualStateSnapshot FromKubectlCronJobsJson(
        string json,
        string clusterContext = "unknown",
        DateTimeOffset? capturedAtUtc = null)
    {
        var captured = capturedAtUtc ?? DateTimeOffset.UtcNow;
        var warnings = new List<string>();
        var components = new List<ObservedComponent>();

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json);
        }
        catch (JsonException ex)
        {
            return Empty(clusterContext, captured,
                [$"kubectl cronjob output is not valid JSON ({ex.Message}); snapshot is empty by fail-closed rule"]);
        }

        using (document)
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object
                || !document.RootElement.TryGetProperty("items", out var items)
                || items.ValueKind != JsonValueKind.Array)
            {
                return Empty(clusterContext, captured,
                    ["kubectl cronjob output has no top-level 'items' array; snapshot is empty by fail-closed rule"]);
            }

            var index = 0;
            foreach (var item in items.EnumerateArray())
            {
                if (TryParseCronJob(item, index, warnings) is { } observed)
                {
                    components.Add(observed);
                }
                index++;
            }
        }

        return new ActualStateSnapshot(
            ComputeSnapshotId(clusterContext, captured, components, warnings),
            clusterContext, captured, components, warnings);
    }

    /// <summary>
    /// Merge two captures of the same cluster into one snapshot — e.g. the
    /// Deployment and CronJob halves of a live feed. Components and warnings
    /// concatenate; the snapshot id is recomputed over the union so the
    /// merged evidence remains citable by digest. A null
    /// <paramref name="extra"/> returns <paramref name="primary"/> unchanged.
    /// </summary>
    public static ActualStateSnapshot Merge(
        ActualStateSnapshot primary, ActualStateSnapshot? extra)
    {
        if (extra is null) return primary;
        var warnings = primary.Warnings.Concat(extra.Warnings).ToList();
        var captured = primary.CapturedAtUtc >= extra.CapturedAtUtc
            ? primary.CapturedAtUtc : extra.CapturedAtUtc;
        if (!string.Equals(primary.ClusterContext, extra.ClusterContext, StringComparison.Ordinal)
            || string.IsNullOrWhiteSpace(primary.ClusterContext)
            || string.Equals(primary.ClusterContext, "unknown", StringComparison.OrdinalIgnoreCase))
        {
            warnings.Add($"snapshot context mismatch or unverified identity: '{primary.ClusterContext}' versus '{extra.ClusterContext}' — merge refused");
            return Empty(primary.ClusterContext, captured, warnings);
        }
        var components = primary.Components.Concat(extra.Components).ToList();
        return new ActualStateSnapshot(
            ComputeSnapshotId(primary.ClusterContext, captured, components, warnings),
            primary.ClusterContext, captured, components, warnings);
    }

    /// <summary>
    /// Parse one CronJob <c>items[]</c> entry. Same fail-closed contract as
    /// <see cref="TryParseDeployment"/>: malformed items are skipped with a
    /// counted warning.
    /// </summary>
    private static ObservedComponent? TryParseCronJob(
        JsonElement item, int index, List<string> warnings)
    {
        if (item.ValueKind != JsonValueKind.Object)
        {
            warnings.Add($"cronjob items[{index}]: not a JSON object — skipped");
            return null;
        }

        if (!item.TryGetProperty("metadata", out var metadata)
            || metadata.ValueKind != JsonValueKind.Object
            || !metadata.TryGetProperty("name", out var nameElement)
            || nameElement.ValueKind != JsonValueKind.String
            || string.IsNullOrWhiteSpace(nameElement.GetString()))
        {
            warnings.Add($"cronjob items[{index}]: missing metadata.name — skipped");
            return null;
        }

        var name = nameElement.GetString()!;
        var ns = "default";
        if (metadata.TryGetProperty("namespace", out var nsElement)
            && nsElement.ValueKind == JsonValueKind.String
            && !string.IsNullOrWhiteSpace(nsElement.GetString()))
        {
            ns = nsElement.GetString()!;
        }

        var suspended = false;
        string? schedule = null;
        if (item.TryGetProperty("spec", out var spec) && spec.ValueKind == JsonValueKind.Object)
        {
            if (spec.TryGetProperty("suspend", out var suspendElement)
                && suspendElement.ValueKind == JsonValueKind.True)
            {
                suspended = true;
            }
            if (spec.TryGetProperty("schedule", out var scheduleElement)
                && scheduleElement.ValueKind == JsonValueKind.String)
            {
                schedule = scheduleElement.GetString();
            }
        }

        // An active (non-suspended) CronJob is a live scheduled workload:
        // desired=ready=1. Suspension is the scale-down fact and maps to 0.
        var desiredReplicas = suspended ? 0 : 1;

        var metadataFacts = new SortedDictionary<string, string>(StringComparer.Ordinal);
        metadataFacts["cronjob.suspend"] = suspended ? "true" : "false";
        if (schedule is not null) metadataFacts["cronjob.schedule"] = schedule;
        if (item.TryGetProperty("status", out var status) && status.ValueKind == JsonValueKind.Object
            && status.TryGetProperty("active", out var activeElement)
            && activeElement.ValueKind == JsonValueKind.Number)
        {
            metadataFacts["cronjob.active"] = activeElement.GetRawText();
        }

        // Job-template container image — the workload the schedule runs.
        string? image = null;
        if (item.TryGetProperty("spec", out var specForJob) && specForJob.ValueKind == JsonValueKind.Object
            && specForJob.TryGetProperty("jobTemplate", out var jobTemplate) && jobTemplate.ValueKind == JsonValueKind.Object
            && jobTemplate.TryGetProperty("spec", out var jobSpec) && jobSpec.ValueKind == JsonValueKind.Object
            && jobSpec.TryGetProperty("template", out var jobPodTemplate) && jobPodTemplate.ValueKind == JsonValueKind.Object
            && jobPodTemplate.TryGetProperty("spec", out var jobPodSpec) && jobPodSpec.ValueKind == JsonValueKind.Object
            && jobPodSpec.TryGetProperty("containers", out var containers) && containers.ValueKind == JsonValueKind.Array)
        {
            var containerCount = 0;
            foreach (var container in containers.EnumerateArray())
            {
                if (container.ValueKind != JsonValueKind.Object) continue;
                if (containerCount == 0
                    && container.TryGetProperty("image", out var imageElement)
                    && imageElement.ValueKind == JsonValueKind.String)
                {
                    image = imageElement.GetString();
                }
                containerCount++;
            }
            metadataFacts["container.count"] = containerCount.ToString(CultureInfo.InvariantCulture);
        }

        if (metadata.TryGetProperty("labels", out var labels) && labels.ValueKind == JsonValueKind.Object)
        {
            foreach (var label in labels.EnumerateObject())
            {
                metadataFacts[$"label.{label.Name}"] = label.Value.ValueKind == JsonValueKind.String
                    ? label.Value.GetString() ?? string.Empty
                    : label.Value.GetRawText();
            }
        }

        return new ObservedComponent(
            name, DesiredComponentKind.CronJob, ns, image,
            desiredReplicas, desiredReplicas, Present: true, metadataFacts);
    }

    /// <summary>
    /// Parse one <c>items[]</c> entry. Returns null for malformed entries and
    /// appends the reason to <paramref name="warnings"/> — skipping is always
    /// accounted for.
    /// </summary>
    private static ObservedComponent? TryParseDeployment(
        JsonElement item, int index, List<string> warnings)
    {
        if (item.ValueKind != JsonValueKind.Object)
        {
            warnings.Add($"items[{index}]: not a JSON object — skipped");
            return null;
        }

        if (!item.TryGetProperty("metadata", out var metadata)
            || metadata.ValueKind != JsonValueKind.Object
            || !metadata.TryGetProperty("name", out var nameElement)
            || nameElement.ValueKind != JsonValueKind.String
            || string.IsNullOrWhiteSpace(nameElement.GetString()))
        {
            warnings.Add($"items[{index}]: missing metadata.name — skipped");
            return null;
        }

        var name = nameElement.GetString()!;
        var ns = "default";
        if (metadata.TryGetProperty("namespace", out var nsElement)
            && nsElement.ValueKind == JsonValueKind.String
            && !string.IsNullOrWhiteSpace(nsElement.GetString()))
        {
            ns = nsElement.GetString()!;
        }

        // spec.replicas: absent means the Kubernetes default of 1; present but
        // non-numeric means the item cannot be trusted — skip it.
        var desiredReplicas = 1;
        if (item.TryGetProperty("spec", out var spec) && spec.ValueKind == JsonValueKind.Object)
        {
            if (spec.TryGetProperty("replicas", out var replicasElement))
            {
                if (replicasElement.ValueKind != JsonValueKind.Number
                    || !replicasElement.TryGetInt32(out desiredReplicas))
                {
                    warnings.Add($"items[{index}] '{name}': spec.replicas is not an integer — skipped");
                    return null;
                }
            }
        }

        var readyReplicas = 0;
        if (item.TryGetProperty("status", out var status) && status.ValueKind == JsonValueKind.Object
            && status.TryGetProperty("readyReplicas", out var readyElement)
            && readyElement.ValueKind == JsonValueKind.Number)
        {
            readyReplicas = readyElement.GetInt32();
        }

        // First container image under spec.template.spec.containers[] — the
        // pod's primary workload image. Absent is allowed (an unpinned
        // deployment) but recorded as observed metadata fact, not warned.
        string? image = null;
        var metadataFacts = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (item.TryGetProperty("spec", out var specForTemplate) && specForTemplate.ValueKind == JsonValueKind.Object
            && specForTemplate.TryGetProperty("template", out var template) && template.ValueKind == JsonValueKind.Object
            && template.TryGetProperty("spec", out var podSpec) && podSpec.ValueKind == JsonValueKind.Object
            && podSpec.TryGetProperty("containers", out var containers) && containers.ValueKind == JsonValueKind.Array)
        {
            var containerCount = 0;
            foreach (var container in containers.EnumerateArray())
            {
                if (container.ValueKind != JsonValueKind.Object)
                {
                    continue;
                }
                if (containerCount == 0
                    && container.TryGetProperty("image", out var imageElement)
                    && imageElement.ValueKind == JsonValueKind.String)
                {
                    image = imageElement.GetString();
                }
                containerCount++;
            }
            metadataFacts["container.count"] = containerCount.ToString(CultureInfo.InvariantCulture);
        }

        // Labels become observable metadata the comparator can check required
        // keys against, under a "label." prefix so provenance is unambiguous.
        if (metadata.TryGetProperty("labels", out var labels) && labels.ValueKind == JsonValueKind.Object)
        {
            foreach (var label in labels.EnumerateObject())
            {
                metadataFacts[$"label.{label.Name}"] = label.Value.ValueKind == JsonValueKind.String
                    ? label.Value.GetString() ?? string.Empty
                    : label.Value.GetRawText();
            }
        }

        return new ObservedComponent(
            name, DesiredComponentKind.Deployment, ns, image,
            readyReplicas, desiredReplicas, Present: true, metadataFacts);
    }

    /// <summary>An empty snapshot still gets a stable id — the warning list is the evidence.</summary>
    private static ActualStateSnapshot Empty(
        string clusterContext, DateTimeOffset captured, List<string> warnings) =>
        new(ComputeSnapshotId(clusterContext, captured, [], warnings), clusterContext, captured,
            [], warnings);

    /// <summary>
    /// Snapshot identity is content-derived: same context, capture instant and
    /// component set produce the same id, so a snapshot can be cited by digest
    /// in divergence reports.
    /// </summary>
    private static string ComputeSnapshotId(
        string clusterContext, DateTimeOffset captured, IReadOnlyList<ObservedComponent> components,
        IReadOnlyList<string> warnings)
    {
        // Canonicalize complete observations, not only replica counts and image.
        // The existing snap- prefix and length are preserved for consumers.
        var observations = components.Select(c => JsonSerializer.Serialize(new
            {
                kind = c.Kind.ToString(), ns = c.Namespace, c.Name, c.Image,
                c.ReadyReplicas, c.DesiredReplicas, c.Present,
                metadata = c.Metadata.OrderBy(kv => kv.Key, StringComparer.Ordinal).ToArray()
            })).Order(StringComparer.Ordinal).ToArray();
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new
        {
            clusterContext,
            captured = captured.UtcDateTime.ToString("O", CultureInfo.InvariantCulture),
            observations,
            warnings = warnings.Order(StringComparer.Ordinal).ToArray()
        });
        return $"snap-{Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant()[..16]}";
    }
}

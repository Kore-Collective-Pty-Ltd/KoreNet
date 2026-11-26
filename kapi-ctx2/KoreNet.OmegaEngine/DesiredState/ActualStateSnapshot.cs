using System.Globalization;
using System.Security.Cryptography;
using System.Text;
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
            ComputeSnapshotId(clusterContext, captured, components),
            clusterContext, captured, components, warnings);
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
        new(ComputeSnapshotId(clusterContext, captured, []), clusterContext, captured,
            [], warnings);

    /// <summary>
    /// Snapshot identity is content-derived: same context, capture instant and
    /// component set produce the same id, so a snapshot can be cited by digest
    /// in divergence reports.
    /// </summary>
    private static string ComputeSnapshotId(
        string clusterContext, DateTimeOffset captured, IReadOnlyList<ObservedComponent> components)
    {
        var material = string.Join("|",
            components.Select(c => $"{c.Kind}:{c.Namespace}:{c.Name}:{c.Image}:{c.ReadyReplicas}/{c.DesiredReplicas}"));
        var bytes = Encoding.UTF8.GetBytes(
            $"{clusterContext}|{captured.UtcDateTime:O}|{material}");
        return $"snap-{Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant()[..16]}";
    }
}

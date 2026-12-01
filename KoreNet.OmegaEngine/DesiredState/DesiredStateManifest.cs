using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The scope a Desired State Manifest governs. Scope plus
/// <see cref="DesiredStateManifest.ScopeKey"/> identifies the boundary the
/// manifest asserts — a region ("southafricanorth"), a bank ("bank-sbzazajj"),
/// or the whole estate (<see cref="Global"/> with a fixed key).
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum DesiredStateScope
{
    Global,
    Region,
    Country,
    Bank,
    Node,
    Workload,
    Fabric,
    LedgerConnector,
    Vault,
    SettlementCorridor,
    OmegaCapability,
}

/// <summary>
/// The deployable kind a desired component asserts. Kinds mirror what
/// <c>kubectl</c> and the helm/deploy pipeline actually emit so observed state
/// can be matched without translation.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum DesiredComponentKind
{
    Deployment,
    HelmRelease,
    ConfigMap,
    ServiceBusEntity,
    CronJob,
    StatefulSet,
    Service,
    Ingress,
}

/// <summary>
/// One component the manifest declares should exist. <see cref="ExpectedImage"/>
/// is optional — when null the comparator does not assert an image. Replica
/// bounds are inclusive on both ends; <see cref="Metadata"/> carries
/// scope-specific expectations (required ports, env-var presence keys, topic
/// names) expressed as required keys with optional expected values.
/// </summary>
public sealed record DesiredComponent(
    string Name,
    DesiredComponentKind Kind,
    string Namespace,
    int MinReplicas,
    int MaxReplicas,
    bool Required,
    IReadOnlyDictionary<string, string> Metadata)
{
    /// <summary>
    /// The image the component must run, or null when the manifest does not
    /// pin one. A null pin is a deliberate non-assertion, not an omission.
    /// </summary>
    public string? ExpectedImage { get; init; }
}

/// <summary>
/// A versioned Desired State Manifest — the declaration half of Ω07
/// OmegaConvergence. Drift detection is meaningless until there is a versioned,
/// content-addressable statement of what should exist; this record is that
/// statement.
/// </summary>
/// <remarks>
/// Manifests are immutable records. A change to any assertion produces a new
/// <see cref="Version"/> and a new <see cref="ComputeContentHash"/> — the hash
/// is the identity a divergence report cites, so two parties comparing the
/// same hash are provably reasoning about the same desired state.
/// </remarks>
public sealed record DesiredStateManifest(
    string ManifestId,
    DesiredStateScope Scope,
    string ScopeKey,
    int Version,
    DateTimeOffset IssuedAtUtc,
    string IssuedBy,
    IReadOnlyList<DesiredComponent> Components)
{
    /// <summary>Serializer options for the canonical form — compact, no field elision.</summary>
    private static readonly JsonSerializerOptions CanonicalJson = new()
    {
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.Never,
    };

    /// <summary>
    /// Deterministic SHA-256 over the manifest's canonical serialization:
    /// components ordered by (Kind, Namespace, Name), metadata keys ordered
    /// ordinally, timestamps rendered invariantly. Equal manifests hash equal
    /// regardless of component declaration order or dictionary insertion
    /// order; any semantic difference changes the digest.
    /// </summary>
    public string ComputeContentHash()
    {
        var canonical = new
        {
            manifestId = ManifestId,
            scope = Scope.ToString(),
            scopeKey = ScopeKey,
            version = Version,
            issuedAtUtc = IssuedAtUtc.UtcDateTime.ToString("O", CultureInfo.InvariantCulture),
            issuedBy = IssuedBy,
            components = Components
                .OrderBy(c => c.Kind.ToString(), StringComparer.Ordinal)
                .ThenBy(c => c.Namespace, StringComparer.Ordinal)
                .ThenBy(c => c.Name, StringComparer.Ordinal)
                .Select(c => new
                {
                    name = c.Name,
                    kind = c.Kind.ToString(),
                    ns = c.Namespace,
                    image = c.ExpectedImage,
                    minReplicas = c.MinReplicas,
                    maxReplicas = c.MaxReplicas,
                    required = c.Required,
                    metadata = c.Metadata
                        .OrderBy(kv => kv.Key, StringComparer.Ordinal)
                        .Select(kv => string.Concat(kv.Key, "=", kv.Value))
                        .ToArray(),
                })
                .ToArray(),
        };

        var bytes = JsonSerializer.SerializeToUtf8Bytes(canonical, CanonicalJson);
        return Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    }
}

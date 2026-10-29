using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Truth Mesh — the canonical versioned Truth Object and dimension graph,
/// including the digital-twin drift surface (directive §10–11, §30).
/// </summary>
/// <remarks>
/// A truth object is versioned and evidence-bound: each dimension's claim is
/// committed to a digest of its supporting evidence, so the mesh can compare
/// any two versions field-by-field. The digital twin is the same structure —
/// twin drift is just a dimension-level diff between desired and observed.
/// </remarks>
public sealed class TruthMeshEngine
{
    public sealed record TruthObject(
        string ObjectId,
        long Version,
        IReadOnlyDictionary<string, string> DimensionClaims, // dimension -> claim
        string EvidenceRoot,
        string ObjectDigest,
        DateTimeOffset IssuedAt);

    public sealed record DimensionDiff(string Dimension, string? Desired, string? Actual);

    /// <summary>Mint a versioned truth object from dimension claims + evidence digests.</summary>
    public TruthObject Mint(
        string objectId, long version,
        IReadOnlyDictionary<string, string> claims,
        IEnumerable<string> evidenceDigests,
        DateTimeOffset issuedAt)
    {
        var evidenceRoot = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes(string.Concat(evidenceDigests.Order(StringComparer.Ordinal)))))
            .ToLowerInvariant();

        var digest = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new SortedDictionary<string, object?>
            {
                ["claims"] = new SortedDictionary<string, string>(
                    claims.ToDictionary(k => k.Key, k => k.Value), StringComparer.Ordinal),
                ["evidenceRoot"] = evidenceRoot,
                ["issuedAt"] = issuedAt.ToString("O"),
                ["objectId"] = objectId,
                ["version"] = version,
            })))).ToLowerInvariant();

        return new TruthObject(objectId, version, claims, evidenceRoot, digest, issuedAt);
    }

    /// <summary>Dimension-level diff between two versions or between desired/observed twins.</summary>
    public IReadOnlyList<DimensionDiff> Diff(TruthObject a, TruthObject b)
    {
        var dims = a.DimensionClaims.Keys.Union(b.DimensionClaims.Keys).Order(StringComparer.Ordinal);
        return dims
            .Where(d =>
            {
                a.DimensionClaims.TryGetValue(d, out var av);
                b.DimensionClaims.TryGetValue(d, out var bv);
                return av != bv;
            })
            .Select(d => new DimensionDiff(d,
                a.DimensionClaims.GetValueOrDefault(d),
                b.DimensionClaims.GetValueOrDefault(d)))
            .ToList();
    }

    /// <summary>Twin-drift report: desired twin vs observed twin.</summary>
    public (bool InSync, IReadOnlyList<DimensionDiff> Drift) TwinDrift(
        TruthObject desiredTwin, TruthObject observedTwin)
    {
        var drift = Diff(desiredTwin, observedTwin);
        return (drift.Count == 0, drift);
    }
}

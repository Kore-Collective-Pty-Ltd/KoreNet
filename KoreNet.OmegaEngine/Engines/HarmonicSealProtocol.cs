using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Harmonic Seal Protocol — recursive sealing over harmonic state.
/// </summary>
/// <remarks>
/// An H-seal commits to an alignment vector: the evidence root, the ledger
/// root, and the dependency root of the state it covers — plus the digests of
/// every child seal it spans. Sealing recursively therefore proves the whole
/// sealed tree is unaltered; altering any leaf breaks every ancestor digest.
/// A seal proves integrity of the recorded state — it never asserts that the
/// underlying controls passed.
/// </remarks>
public sealed class HarmonicSealProtocol
{
    public sealed record AlignmentVector(
        string EvidenceRoot, string LedgerRoot, string DependencyRoot);

    public sealed record HSeal(
        string SealId,
        AlignmentVector Vector,
        IReadOnlyList<string> ChildDigests,
        string Digest,
        DateTimeOffset IssuedAt);

    /// <summary>Create an H-seal committing to the vector and child seals.</summary>
    public HSeal Seal(string sealId, AlignmentVector vector,
        IReadOnlyList<HSeal>? children = null, DateTimeOffset? issuedAt = null)
    {
        var childDigests = (children ?? [])
            .Select(c => c.Digest).Order(StringComparer.Ordinal).ToList();
        var digest = DigestOf(sealId, vector, childDigests, issuedAt ?? DateTimeOffset.UtcNow);
        return new HSeal(sealId, vector, childDigests, digest, issuedAt ?? DateTimeOffset.UtcNow);
    }

    /// <summary>Recompute and compare — any field drift invalidates the seal.</summary>
    public bool Verify(HSeal seal, IReadOnlyList<HSeal>? children = null)
    {
        var expectedChildren = (children ?? [])
            .Select(c => c.Digest).Order(StringComparer.Ordinal).ToList();
        if (!expectedChildren.SequenceEqual(seal.ChildDigests))
        {
            return false;
        }
        return seal.Digest == DigestOf(seal.SealId, seal.Vector, seal.ChildDigests, seal.IssuedAt);
    }

    /// <summary>Recursive verification: a seal is sound only if its children are.</summary>
    public bool VerifyTree(HSeal root, IReadOnlyDictionary<string, HSeal> childrenById)
    {
        var children = root.ChildDigests
            .Select(d => childrenById.Values.FirstOrDefault(c => c.Digest == d))
            .ToList();
        if (children.Any(c => c is null))
        {
            return false;
        }
        return Verify(root, children!)
               && children.All(c => VerifyTree(c!, childrenById));
    }

    private static string DigestOf(string sealId, AlignmentVector v,
        IReadOnlyList<string> childDigests, DateTimeOffset issuedAt)
    {
        var payload = JsonSerializer.Serialize(new SortedDictionary<string, object?>
        {
            ["children"] = childDigests,
            ["dependencyRoot"] = v.DependencyRoot,
            ["evidenceRoot"] = v.EvidenceRoot,
            ["issuedAt"] = issuedAt.ToString("O"),
            ["ledgerRoot"] = v.LedgerRoot,
            ["sealId"] = sealId,
        });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload)))
            .ToLowerInvariant();
    }
}

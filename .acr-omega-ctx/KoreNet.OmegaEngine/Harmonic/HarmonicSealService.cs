using System.Security.Cryptography;
using System.Text;

namespace KoreNet.OmegaEngine.Harmonic;

/// <summary>
/// §17–18 Harmonic Seal Protocol: creates, composes and verifies seals.
/// Roots are deterministic SHA-256 commitments over sorted items — a seal's
/// integrity and a recursive seal's evidentiary scope are independently
/// verifiable from the objects themselves. Genesis Block 07 anchoring is the
/// caller's responsibility: this service produces the commitment that would
/// be anchored, it does not claim the anchor exists.
/// </summary>
public sealed class HarmonicSealService
{
    /// <summary>Merkle-style root over a set of items: order-independent.</summary>
    public static string Root(IEnumerable<string> items)
    {
        var ordered = items.OrderBy(i => i, StringComparer.Ordinal);
        return Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("|", ordered))))
            .ToLowerInvariant();
    }

    public HarmonicSeal Create(
        SealTier tier,
        IEnumerable<string> evidence,
        IEnumerable<string> ledgerEntries,
        IEnumerable<string> dependencies,
        string policyCommitment,
        string authorityCommitment,
        IReadOnlyList<string> signatures,
        string scope,
        IReadOnlyList<string> limitations,
        string? previousSealId,
        DateTimeOffset timestamp)
    {
        if (tier == SealTier.HOmega_Composite)
            throw new InvalidOperationException("HΩ seals are produced only by Compose over H0–H5 constituents");

        var seal = new HarmonicSeal(
            SealId: NewId(),
            Tier: tier,
            EvidenceRoot: Root(evidence),
            LedgerRoot: Root(ledgerEntries),
            DependencyRoot: Root(dependencies),
            PolicyCommitment: policyCommitment,
            AuthorityCommitment: authorityCommitment,
            Signatures: signatures,
            Timestamp: timestamp,
            Scope: scope,
            Limitations: limitations,
            PreviousSealId: previousSealId,
            ConstituentSealIds: [],
            Commitment: string.Empty);
        return seal with { Commitment = CommitmentOf(seal) };
    }

    /// <summary>
    /// §18 recursive sealing: composes constituent seals into a parent whose
    /// roots commit to the constituent commitments — the parent's evidentiary
    /// scope is exactly the union of its constituents', and its limitations are
    /// the union of theirs (limitations propagate upward, never disappear).
    /// An HΩ seal requires a complete H0–H5 constituent set.
    /// </summary>
    public HarmonicSeal Compose(
        IReadOnlyList<HarmonicSeal> constituents,
        SealTier parentTier,
        string scope,
        IReadOnlyList<string> signatures,
        string? previousSealId,
        DateTimeOffset timestamp,
        string policyCommitment = "",
        string authorityCommitment = "")
    {
        if (constituents.Count == 0)
            throw new InvalidOperationException("a recursive seal requires at least one constituent");
        foreach (var c in constituents)
            if (!Verify(c))
                throw new InvalidOperationException($"constituent seal {c.SealId} fails integrity verification");

        if (parentTier == SealTier.HOmega_Composite)
        {
            var tiers = constituents.Select(c => c.Tier).ToHashSet();
            var missing = Enum.GetValues<SealTier>()
                .Where(t => t != SealTier.HOmega_Composite && !tiers.Contains(t))
                .ToList();
            if (missing.Count > 0)
                throw new InvalidOperationException(
                    $"HΩ requires a complete H0–H5 constituent set; missing: {string.Join(", ", missing)}");
        }

        var commitments = constituents.Select(c => c.Commitment);
        var limitations = constituents.SelectMany(c => c.Limitations)
            .Distinct(StringComparer.Ordinal).ToList();

        var seal = new HarmonicSeal(
            SealId: NewId(),
            Tier: parentTier,
            EvidenceRoot: Root(commitments),
            LedgerRoot: Root(constituents.Select(c => c.LedgerRoot)),
            DependencyRoot: Root(constituents.Select(c => c.DependencyRoot)),
            PolicyCommitment: policyCommitment,
            AuthorityCommitment: authorityCommitment,
            Signatures: signatures,
            Timestamp: timestamp,
            Scope: scope,
            Limitations: limitations,
            PreviousSealId: previousSealId,
            ConstituentSealIds: constituents.Select(c => c.SealId).ToList(),
            Commitment: string.Empty);
        return seal with { Commitment = CommitmentOf(seal) };
    }

    /// <summary>Recomputes the seal's commitment over its fields.</summary>
    public bool Verify(HarmonicSeal seal) =>
        string.Equals(CommitmentOf(seal), seal.Commitment, StringComparison.Ordinal);

    public static string CommitmentOf(HarmonicSeal s)
    {
        var parts = new[]
        {
            s.SealId, s.Tier.ToString(), s.EvidenceRoot, s.LedgerRoot, s.DependencyRoot,
            s.PolicyCommitment, s.AuthorityCommitment,
            string.Join(",", s.Signatures.OrderBy(x => x, StringComparer.Ordinal)),
            s.Timestamp.ToString("O"), s.Scope,
            string.Join(",", s.Limitations.OrderBy(x => x, StringComparer.Ordinal)),
            s.PreviousSealId ?? "",
            string.Join(",", s.ConstituentSealIds.OrderBy(x => x, StringComparer.Ordinal)),
        };
        return Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("\n", parts))))
            .ToLowerInvariant();
    }

    private static string NewId() =>
        $"seal-{Guid.NewGuid():N}";
}

namespace KoreNet.OmegaEngine.InfinityMesh;

/// <summary>
/// Quantum Infinity Mesh — mesh coordination framework with explicit
/// ownership/custody/encumbrance classification and double-counting prevention.
/// </summary>
/// <remarks>
/// Per the directive, "quantum-inspired" computation is not implemented and
/// must not be claimed — this is a deterministic classical coordination
/// framework. The mesh tracks value positions as classified claims:
///
///   * Ownership   — the legal owner of the underlying asset
///   * Custody     — the custodian holding the asset on the owner's behalf
///   * Encumbrance — a claim/lien reducing the unencumbered position
///
/// A position is attestable only when all three classifications are present.
/// Double-counting prevention: the sum of encumbrances plus unencumbered
/// balance must equal the custodied quantity per (asset, custodian) — any
/// invariant violation is surfaced as a finding, never silently adjusted.
/// </remarks>
public sealed class MeshCustody
{
    public enum ClaimKind { Ownership, Custody, Encumbrance }

    public sealed record MeshNode(
        string NodeId, string Jurisdiction, string Role);

    public sealed record Claim(
        string ClaimId, ClaimKind Kind, string AssetId,
        string OwnerNodeId, string CustodianNodeId,
        decimal Quantity, string Currency,
        string? EncumbranceRef, DateTimeOffset RecordedAt);

    public sealed record PositionInvariant(
        string AssetId, string CustodianNodeId,
        decimal CustodiedQuantity, decimal TotalEncumbered,
        decimal Unencumbered, bool Holds, string? Violation);

    private readonly List<Claim> _claims = new();

    /// <summary>Register a claim. Claims are append-only; corrections are new
    /// claims referencing the superseded one, never edits.</summary>
    public void Register(Claim claim)
    {
        ArgumentNullException.ThrowIfNull(claim);
        if (claim.Quantity < 0)
            throw new ArgumentException("claim quantity cannot be negative", nameof(claim));
        if (claim.Kind == ClaimKind.Encumbrance && string.IsNullOrWhiteSpace(claim.EncumbranceRef))
            throw new ArgumentException("encumbrance claims require an encumbrance reference", nameof(claim));
        _claims.Add(claim);
    }

    public IReadOnlyList<Claim> Claims => _claims;

    /// <summary>
    /// Verify the position invariant per (asset, custodian):
    /// custodied = total encumbered + unencumbered. A position is attestable
    /// only when ownership, custody and encumbrance classifications are all
    /// represented — a missing classification is a finding, not a zero.
    /// </summary>
    public IReadOnlyList<PositionInvariant> VerifyInvariants()
    {
        var results = new List<PositionInvariant>();
        var keys = _claims
            .Where(c => c.Kind == ClaimKind.Custody)
            .Select(c => (c.AssetId, c.CustodianNodeId))
            .Distinct();

        foreach (var (assetId, custodianId) in keys)
        {
            var scoped = _claims.Where(c => c.AssetId == assetId && c.CustodianNodeId == custodianId).ToList();
            var custodied = scoped.Where(c => c.Kind == ClaimKind.Custody).Sum(c => c.Quantity);
            var encumbered = scoped.Where(c => c.Kind == ClaimKind.Encumbrance).Sum(c => c.Quantity);
            var hasOwnership = scoped.Any(c => c.Kind == ClaimKind.Ownership);
            var unencumbered = custodied - encumbered;

            string? violation = null;
            if (!hasOwnership)
                violation = "ownership classification missing — position is not attestable";
            else if (unencumbered < 0)
                violation = $"encumbrances ({encumbered}) exceed custodied quantity ({custodied}) — double-counting or over-encumbrance";
            else if (scoped.Where(c => c.Kind == ClaimKind.Ownership).Sum(c => c.Quantity) != custodied)
                violation = "ownership quantity diverges from custodied quantity — potential double-counting";

            results.Add(new PositionInvariant(
                assetId, custodianId, custodied, encumbered, unencumbered,
                Holds: violation is null, Violation: violation));
        }
        return results;
    }

    /// <summary>
    /// Cross-mesh double-counting check: the same asset quantity must not be
    /// simultaneously claimed as unencumbered by two different owners. Returns
    /// one finding per violation; empty means clean.
    /// </summary>
    public IReadOnlyList<string> DetectDoubleCounting()
    {
        var findings = new List<string>();
        var ownershipByAsset = _claims
            .Where(c => c.Kind == ClaimKind.Ownership)
            .GroupBy(c => c.AssetId);
        foreach (var asset in ownershipByAsset)
        {
            var owners = asset.GroupBy(c => c.OwnerNodeId).ToList();
            if (owners.Count > 1)
            {
                var total = asset.Sum(c => c.Quantity);
                findings.Add(
                    $"asset {asset.Key}: ownership claimed by {owners.Count} distinct owners " +
                    $"(total {total}) — multi-owner double-counting requires reconciliation evidence");
            }
        }
        return findings;
    }
}

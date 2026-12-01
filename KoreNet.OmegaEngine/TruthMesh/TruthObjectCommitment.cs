using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.OmegaEngine.TruthMesh;

/// <summary>
/// Deterministic serialization and cryptographic commitment for
/// <see cref="TruthObject"/> (§10). The canonical form is a fixed field order
/// with ordinally sorted lists and invariant formatting — the same object
/// serialises identically on any host, so the SHA-256 commitment is
/// independently verifiable by any party holding the record.
/// </summary>
public static class TruthObjectCommitment
{
    public static string Canonical(TruthObject t)
    {
        var sb = new StringBuilder(512);
        Field(sb, "version", t.Version.ToString(CultureInfo.InvariantCulture));
        Field(sb, "event", t.EventId);
        Field(sb, "txn", t.TransactionId);
        Field(sb, "institution", t.InstitutionId);
        Field(sb, "account", t.AccountRef);
        Field(sb, "ledger", t.LedgerRef);
        Field(sb, "asset", t.Asset);
        Field(sb, "currency", t.Currency);
        Field(sb, "amount", t.Amount.ToString("0.########", CultureInfo.InvariantCulture));
        Field(sb, "jurisdiction", t.Jurisdiction);
        Field(sb, "authority", t.SourceAuthority);
        Field(sb, "truth", t.Classification.ToString());
        Field(sb, "reconciliation", t.Reconciliation.ToString());
        Field(sb, "finality", t.Finality.ToString());
        Field(sb, "liquidity", t.LiquidityClassification);
        Field(sb, "valid_from", t.ValidFrom.ToString("O", CultureInfo.InvariantCulture));
        Field(sb, "recorded_at", t.RecordedAt.ToString("O", CultureInfo.InvariantCulture));
        Field(sb, "evidence", List(t.EvidenceRefs));
        Field(sb, "provenance", List(t.Provenance));
        Field(sb, "identity", List(t.IdentityRefs));
        Field(sb, "dependencies", List(t.DependencyRefs));
        Field(sb, "cascades", List(t.CascadeRefs));
        Field(sb, "seals", List(t.SealRefs));
        Field(sb, "anchors", List(t.GenesisAnchorRefs));
        return sb.ToString();
    }

    public static string Of(TruthObject t) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(Canonical(t)))).ToLowerInvariant();

    /// <summary>Verify a previously computed commitment against the record.</summary>
    public static bool Verify(TruthObject t, string commitment) =>
        string.Equals(Of(t), commitment, StringComparison.OrdinalIgnoreCase);

    private static void Field(StringBuilder sb, string name, string value) =>
        sb.Append(name).Append('=').Append(Escape(value)).Append('\n');

    private static string List(IReadOnlyList<string> items) =>
        string.Join(",", items.OrderBy(i => i, StringComparer.Ordinal).Select(Escape));

    private static string Escape(string v) =>
        v.Replace("\\", "\\\\", StringComparison.Ordinal)
         .Replace("\n", "\\n", StringComparison.Ordinal)
         .Replace("=", "\\=", StringComparison.Ordinal);
}

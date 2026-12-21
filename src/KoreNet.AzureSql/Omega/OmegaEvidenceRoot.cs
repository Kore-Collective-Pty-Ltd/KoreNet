using System.Security.Cryptography;
using System.Text;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Computes the SHA-256 root over a set of evidence digests.
/// </summary>
/// <remarks>
/// The root is order-independent: evidence items are sorted by digest before
/// folding, so the same set always yields the same root regardless of
/// submission order. An empty set has no root — callers must treat null as
/// "no evidence", never as "evidence passed".
/// </remarks>
public static class OmegaEvidenceRoot
{
    /// <summary>SHA-256 over the sorted evidence digests. Null when the set is empty.</summary>
    public static string? Compute(IEnumerable<string> evidenceSha256Digests)
    {
        var sorted = evidenceSha256Digests
            .Where(d => d.Length == 64)
            .OrderBy(d => d, StringComparer.Ordinal)
            .ToList();

        if (sorted.Count == 0)
        {
            return null;
        }

        var input = Encoding.UTF8.GetBytes(string.Concat(sorted));
        return Convert.ToHexString(SHA256.HashData(input)).ToLowerInvariant();
    }
}

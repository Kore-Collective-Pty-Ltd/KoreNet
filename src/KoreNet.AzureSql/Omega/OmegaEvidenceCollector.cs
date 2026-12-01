using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Produces cryptographically verifiable evidence over real artefacts
/// (directive §2.2, C01/C02).
/// </summary>
/// <remarks>
/// A source evidence item is the SHA-256 of actual bytes — a file's content or
/// the folded digest of a directory's members. Nothing here invents a result:
/// an artefact that cannot be hashed produces no evidence item at all.
/// </remarks>
public static class OmegaEvidenceCollector
{
    public sealed record CollectedEvidence(
        string EvidenceType,
        string? Dimension,
        string Sha256,
        string Uri,
        string Scope);

    /// <summary>
    /// Hash each declared source artefact of a capability. Files hash their
    /// bytes; directories fold the sorted digests of their immediate members.
    /// Returns one SOURCE_CODE item per artefact that exists.
    /// </summary>
    public static IReadOnlyList<CollectedEvidence> CollectSourceEvidence(
        string repoRoot, OmegaCapability capability)
    {
        var paths = JsonSerializer.Deserialize<List<string>>(capability.SourceRepositories) ?? [];
        var items = new List<CollectedEvidence>();

        foreach (var rel in paths)
        {
            var full = Path.Combine(repoRoot, rel);
            string? sha = null;

            if (File.Exists(full))
            {
                sha = Convert.ToHexString(
                    SHA256.HashData(File.ReadAllBytes(full))).ToLowerInvariant();
            }
            else if (Directory.Exists(full))
            {
                var memberDigests = Directory.EnumerateFileSystemEntries(full)
                    .OrderBy(p => p, StringComparer.Ordinal)
                    .Select(p => File.Exists(p)
                        ? Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant()
                        : $"dir:{Path.GetFileName(p)}")
                    .ToList();
                sha = Convert.ToHexString(
                    SHA256.HashData(Encoding.UTF8.GetBytes(string.Concat(memberDigests))))
                    .ToLowerInvariant();
            }

            if (sha is not null)
            {
                items.Add(new CollectedEvidence(
                    OmegaEvidenceType.SourceCode,
                    OmegaDimension.ImplementationCompleteness,
                    sha, rel, $"source:{capability.CapabilityId}"));
            }
        }

        return items;
    }

    /// <summary>
    /// Hash a build receipt/log — C02 evidence that the source produced a
    /// verifiable artefact. Null when the file does not exist.
    /// </summary>
    public static CollectedEvidence? CollectBuildEvidence(string buildLogPath)
    {
        if (!File.Exists(buildLogPath))
        {
            return null;
        }
        var sha = Convert.ToHexString(
            SHA256.HashData(File.ReadAllBytes(buildLogPath))).ToLowerInvariant();
        return new CollectedEvidence(
            OmegaEvidenceType.Build,
            OmegaDimension.SourceCodeIntegrity,
            sha, buildLogPath, "build-receipt");
    }
}

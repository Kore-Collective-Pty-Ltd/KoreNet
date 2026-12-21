namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §6 discovery feed — measures what the catalogue's DiscoveredImplementations
/// claims against the actual repository. An entry whose discovered module
/// paths exist on disk earns Implementation=Partial evidence (real code exists;
/// coverage is unverified). Entries with nothing found stay Discovered —
/// presence is measured, never assumed.
/// </summary>
public sealed class OmegaRepoDiscoveryFeed
{
    public sealed record RepoScanResult(
        IReadOnlyDictionary<string, OmegaEndStateEvidence> Evidence,
        IReadOnlyList<string> MissingPaths);

    public RepoScanResult Collect(IReadOnlyList<OmegaCatalogueEntry> catalogue, string repoRoot)
    {
        var evidence = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        var missing = new List<string>();

        foreach (var entry in catalogue)
        {
            if (entry.DiscoveredImplementations.Count == 0) continue;

            var found = entry.DiscoveredImplementations
                .Where(p => Path.Exists(Path.Combine(repoRoot, p.Replace('/', Path.DirectorySeparatorChar))))
                .ToList();
            var notFound = entry.DiscoveredImplementations.Except(found, StringComparer.Ordinal).ToList();
            missing.AddRange(notFound.Select(p => $"{entry.CatalogueId}:{p}"));

            if (found.Count == 0) continue;
            evidence[entry.CatalogueId] = new OmegaEndStateEvidence(
                entry.CatalogueId, Assessed: true, OmegaImplementationStatus.Partial,
                OmegaAcceptance.None, [], [],
                notFound.Select(p => $"declared implementation path missing: {p}").ToList())
            { Source = $"repo-scan:{repoRoot}", Verification = OmegaEvidenceVerification.Verified };
        }

        return new RepoScanResult(evidence, missing);
    }
}

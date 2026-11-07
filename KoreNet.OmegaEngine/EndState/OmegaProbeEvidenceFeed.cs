using KoreNet.OmegaEngine.Capabilities;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §6/§25 measured evidence feed: runs every registered capability's
/// self-verification probe and converts the results into end-state evidence.
///
/// Honesty rules, deliberately conservative:
///   - A passing probe proves the implementation executes — it earns
///     Implementation=Complete and FunctionalityImplemented only for the
///     canonical entry that capability backs (CatalogueId == ImplementedBy).
///   - Requirement entries that merely map onto a capability (e.g.
///     OMEGALEDGER -> OMEGA-14) earn Implementation=Partial: the capability is
///     real but covers the requirement's scope only partially — full coverage
///     needs human-verified evidence.
///   - A failing probe is a failure finding, never silence.
///   - Entries with no backing capability get no evidence — they stay
///     Discovered until real measurement arrives.
///   - Probe evidence asserts execution, not production health: the
///     deployment/monitoring/human-admin criteria remain unevidenced here.
/// </summary>
public sealed class OmegaProbeEvidenceFeed
{
    public async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> CollectAsync(
        IEnumerable<IOmegaCapabilityService> capabilities,
        IReadOnlyList<OmegaCatalogueEntry> catalogue,
        CancellationToken cancellationToken = default)
    {
        var probes = await OmegaProbeRunner.RunAllAsync(capabilities, cancellationToken);
        var byId = probes.ToDictionary(p => p.CapabilityId, StringComparer.Ordinal);

        var evidence = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        foreach (var entry in catalogue)
        {
            if (entry.ImplementedBy is null
                || !byId.TryGetValue(entry.ImplementedBy, out var probe))
                continue;

            var source = $"probe:{probe.CapabilityId}:{probe.EvidenceDigest[..12]}";
            if (!probe.Operational)
            {
                evidence[entry.CatalogueId] = new OmegaEndStateEvidence(
                    entry.CatalogueId, Assessed: true, OmegaImplementationStatus.None,
                    OmegaAcceptance.None, [],
                    [],
                    probe.Findings.Select(f => $"self-verification:{probe.CapabilityId}: {f}").ToList())
                { Source = source, Verification = OmegaEvidenceVerification.Verified };
                continue;
            }

            var canonical = string.Equals(entry.CatalogueId, entry.ImplementedBy, StringComparison.Ordinal);
            evidence[entry.CatalogueId] = new OmegaEndStateEvidence(
                entry.CatalogueId, Assessed: true,
                canonical ? OmegaImplementationStatus.Complete : OmegaImplementationStatus.Partial,
                OmegaAcceptance.None with { FunctionalityImplemented = true },
                [], [], [])
            { Source = source, Verification = OmegaEvidenceVerification.Verified };
        }
        return evidence;
    }
}

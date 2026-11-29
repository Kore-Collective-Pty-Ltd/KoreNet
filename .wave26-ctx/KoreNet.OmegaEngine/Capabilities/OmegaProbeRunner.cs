namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Runs every registered capability's self-verification probe and returns the
/// committed results, ordered by capability id. The runner is transport-free:
/// whoever invoked it (worker, CLI, CI step) maps each probe onto the
/// certification boundary's SubmitOmegaProbe intake — the registry owns how
/// probe evidence is stored and what status it derives.
/// </summary>
/// <remarks>
/// Probes run in registration order but are collected into a stable ordering
/// so the emitted evidence sequence is deterministic. A probe that throws is
/// reported as Operational=false with the exception as its finding — a
/// capability that cannot even self-verify must not appear healthy.
/// </remarks>
public static class OmegaProbeRunner
{
    public static async Task<IReadOnlyList<OmegaCapabilityProbe>> RunAllAsync(
        IEnumerable<IOmegaCapabilityService> capabilities,
        CancellationToken cancellationToken = default)
    {
        var tasks = capabilities
            .OrderBy(c => c.Descriptor.CapabilityId, StringComparer.Ordinal)
            .Select(ProbeSafely)
            .ToList();

        return await Task.WhenAll(tasks);

        async Task<OmegaCapabilityProbe> ProbeSafely(IOmegaCapabilityService capability)
        {
            try
            {
                return await capability.ProbeAsync(cancellationToken);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                var finding = $"probe threw {ex.GetType().Name}: {ex.Message}";
                return new OmegaCapabilityProbe(
                    capability.Descriptor.CapabilityId,
                    Operational: false,
                    new Dictionary<string, string>(),
                    [finding],
                    OmegaProbeDigest.Of([finding, capability.Descriptor.CapabilityId]));
            }
        }
    }
}

using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;

namespace KoreNet.Qgm.Presence;

/// <summary>
/// Spec §16 — the combined presence layer. Composes awareness, presence registry,
/// observer registry, observation policy, context resolution, facet projection,
/// the observation event store, behaviour transitions and entanglement resolution
/// behind one facade so hosts consume a single surface.
/// </summary>
public interface IKoreQuantumPresenceFabric
{
    IKoreAwarenessEngine Awareness { get; }
    IKorePresenceFabric Presence { get; }
    IKoreObservabilityFabric Observability { get; }
    IKoreEntanglementFabric Entanglements { get; }
}

public sealed class KoreQuantumPresenceFabric : IKoreQuantumPresenceFabric
{
    public KoreQuantumPresenceFabric(
        IKoreAwarenessEngine awareness,
        IKorePresenceFabric presence,
        IKoreObservabilityFabric observability,
        IKoreEntanglementFabric entanglements)
    {
        Awareness = awareness;
        Presence = presence;
        Observability = observability;
        Entanglements = entanglements;
    }

    public IKoreAwarenessEngine Awareness { get; }
    public IKorePresenceFabric Presence { get; }
    public IKoreObservabilityFabric Observability { get; }
    public IKoreEntanglementFabric Entanglements { get; }
}

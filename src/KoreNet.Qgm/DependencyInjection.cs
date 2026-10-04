using KoreNet.Qgm.Cognitive;
using KoreNet.Qgm.Convergence;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Identity;
using KoreNet.Qgm.Passport;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Status;
using KoreNet.Qgm.Topology;
using KoreNet.Qgm.Truth;
using KoreNet.Qgm.Unification;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace KoreNet.Qgm;

public static class DependencyInjection
{
    /// <summary>
    /// Registers the QGM Infinity fabric. The caller MUST have registered the KSSCP
    /// core first (<c>AddKoreNetKsscp</c>) — QGM consumes KsscpRegistries (mandates,
    /// delegations, boundaries) and the shared IKsscpEventSink event pipeline, and
    /// fails closed without them.
    /// </summary>
    public static IServiceCollection AddKoreNetQgm(this IServiceCollection services)
    {
        // Identity + disclosure
        services.AddSingleton<IKoreIdFacetRegistry, KoreIdFacetRegistry>();
        services.AddSingleton<IKorePassportPolicyEngine, KorePassportPolicyEngine>();

        // Provenance + relationships
        services.AddSingleton<IKoreInformationGenesisFabric, KoreInformationGenesisFabric>();
        services.AddSingleton<IKoreEntanglementFabric, KoreEntanglementFabric>();

        // Awareness / presence / observability (§16 composition)
        services.AddSingleton<IKorePresenceFabric, KorePresenceFabric>();
        services.AddSingleton<IKoreAwarenessEngine, KoreAwarenessEngine>();
        services.AddSingleton<IKoreObservabilityFabric, KoreObservabilityFabric>();
        services.AddSingleton<IKoreQuantumPresenceFabric, KoreQuantumPresenceFabric>();

        // Topology graph-of-graphs
        services.AddSingleton<PhysicalTopologyGraph>();
        services.AddSingleton<LogicalTopologyGraph>();
        services.AddSingleton<TrustTopologyGraph>();
        services.AddSingleton<MonetaryTopologyGraph>();
        services.AddSingleton<IQgmEntanglementMap, QgmEntanglementMap>();

        // Privacy + bank truth
        services.AddSingleton<IPiiFirewall, PiiFirewall>();
        services.AddSingleton<IBankTruthRoot, BankTruthRoot>();

        // Unification + convergence + recursive loop
        services.AddSingleton<IKoreUnificationFabric, KoreUnificationFabric>();
        services.AddSingleton<IKoreConvergenceEngine, KoreConvergenceEngine>();
        services.AddSingleton<IKoreImpactResolver, KoreImpactResolver>();
        services.AddSingleton<IKoreInfinityLoop, KoreInfinityLoop>();

        // Cognitive plane — advisory only, never authoritative (§47)
        services.AddSingleton<IEvidenceGapDetector, EvidenceGapDetector>();
        services.AddSingleton<IEntanglementAnomalyDetector, EntanglementAnomalyDetector>();
        services.AddSingleton<ITopologyAnomalyDetector, TopologyAnomalyDetector>();
        services.AddSingleton<IConvergencePredictor, ConvergencePredictor>();
        services.AddSingleton<ITrustRiskModel, TrustRiskModel>();
        services.AddSingleton<IObservationPlanner, ObservationPlanner>();
        services.AddSingleton<IAdaptiveRoutingModel, AdaptiveRoutingModel>();
        services.AddSingleton<IPolicyRecommendationEngine, PolicyRecommendationEngine>();
        services.AddSingleton<IModelGovernanceRegistry, ModelGovernanceRegistry>();
        services.AddSingleton<IModelDriftMonitor, ModelDriftMonitor>();
        services.AddSingleton<IKoreCognitiveFeedbackFabric, KoreCognitiveFeedbackFabric>();

        // Command-center read model
        services.AddSingleton<IQgmCommandCenter, QgmCommandCenter>();
        return services;
    }

    /// <summary>
    /// Registers the full QGM fabric (as <see cref="AddKoreNetQgm"/>) and then
    /// binds the durable EF-backed identity registry
    /// (<see cref="EfKoreIdFacetRegistry"/>) over <see cref="IKoreIdFacetRegistry"/>.
    /// The host must register FabricDbContext (AddFabricData) first.
    /// The EF registry is a singleton backed by IServiceScopeFactory, so all
    /// existing singleton consumers keep working unchanged.
    /// </summary>
    public static IServiceCollection AddKoreNetQgmDurable(this IServiceCollection services)
    {
        services.AddKoreNetQgm();
        services.Replace(ServiceDescriptor.Singleton<IKoreIdFacetRegistry, EfKoreIdFacetRegistry>());
        return services;
    }
}

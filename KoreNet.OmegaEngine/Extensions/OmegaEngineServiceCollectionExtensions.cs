using Azure.Identity;
using Azure.Messaging.ServiceBus;
using KoreNet.Governance.Contracts;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Layers;
using KoreNet.OmegaEngine.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.OmegaEngine.Extensions;

/// <summary>
/// DI registration for all 3 mandatory omega layers, monitoring, and intervention services.
/// </summary>
public static class OmegaEngineServiceCollectionExtensions
{
    public static IServiceCollection AddOmegaEngine(
        this IServiceCollection services,
        string? serviceBusConnectionString,
        string? serviceBusNamespaceFqdn = null)
    {
        // Omega layers
        services.AddSingleton<IOmegaLayer, ReflexiveOmegaLayer>();
        services.AddSingleton<IOmegaLayer, TeleologicalOmegaLayer>();
        services.AddSingleton<IOmegaLayer, SovereignFoundationalOmegaLayer>();

        // Prefer Workload Identity; retain a validated SAS connection string for local recovery.
        services.AddSingleton(_ => !string.IsNullOrWhiteSpace(serviceBusNamespaceFqdn)
            ? new ServiceBusClient(serviceBusNamespaceFqdn, new WorkloadIdentityCredential())
            : new ServiceBusClient(serviceBusConnectionString
                ?? throw new InvalidOperationException("OmegaEngine Service Bus authentication is not configured.")));

        // System intervention via Azure Service Bus
        services.AddSingleton<ISystemIntervention, AzureServiceBusSystemIntervention>();

        // Sentinel escalation handler
        services.AddSingleton<SentinelEscalationHandler>();

        // Continuous omega monitoring background service
        services.AddHostedService<OmegaMonitoringService>();

        return services;
    }

    /// <summary>
    /// The fourteen certifiable Omega capability services (Ω06, Ω07, Ω09–Ω20).
    /// Each probes itself deterministically; capabilities wired to the live
    /// registry (Nexus, Singularity, Resonance, Omniscience) resolve their view
    /// from the registered set.
    /// </summary>
    public static IServiceCollection AddOmegaCapabilities(this IServiceCollection services)
    {
        services.AddSingleton<IOmegaCapabilityService, OmegaTranscendentalService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaUltraService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaUnificationService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaConvergenceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaContinuumService>();
        // The registry-consuming aggregates take IServiceProvider and resolve
        // the enumerable lazily inside ProbeAsync — registering them directly
        // would make the enumerable circular.
        services.AddSingleton<IOmegaCapabilityService>(sp => new OmegaNexusService(sp));
        services.AddSingleton<IOmegaCapabilityService>(sp => new OmegaSingularityService(sp));
        services.AddSingleton<IOmegaCapabilityService>(sp => new OmegaResonanceService(sp));
        services.AddSingleton<IOmegaCapabilityService>(sp => new OmegaOmniscienceService(sp));
        services.AddSingleton<IOmegaCapabilityService, OmegaSymmetryService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaEternityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaEquilibriumService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSynthesisService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAutogenesisService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaFullService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaFinalService>();
        return services;
    }
}

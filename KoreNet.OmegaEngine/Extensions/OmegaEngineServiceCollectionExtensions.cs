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
    /// All twenty certifiable Omega capability services (Ω01–Ω20).
    /// Each probes itself deterministically; capabilities wired to the live
    /// registry (Nexus, Singularity, Resonance, Omniscience) resolve their view
    /// from the registered set.
    /// </summary>
    public static IServiceCollection AddOmegaCapabilities(this IServiceCollection services)
    {
        services.AddSingleton<IOmegaCapabilityService, OmegaTranscendentalService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaUltraService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCelestialService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaPrimeService>();
        services.AddSingleton<IOmegaCapabilityService, Omega777Service>();
        services.AddSingleton<IOmegaCapabilityService, OmegaUnificationService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaGenesisService>();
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

    /// <summary>
    /// The Omega subsystem services that support the capabilities — stateless
    /// engines only. Stateful stores (ICascadeStore) and per-scope graphs are
    /// wired by the host with real persistence, never defaulted here.
    /// </summary>
    public static IServiceCollection AddOmegaSubsystems(this IServiceCollection services)
    {
        services.AddSingleton<Harmonic.HarmonicSealService>();

        // Truth mesh: the canonical graph (singleton — shared evidence view per host).
        services.AddSingleton<TruthMesh.TruthGraph>();

        // Cascade subsystem: definitions are code-fixed and validated acyclic at
        // construction; the stage handler fails closed on stages with no real
        // implementation (DomainCascadeHandler) and delegates Evidence/Ledger/
        // Reconciliation/Settlement stages to the scoped FinancialTruthEnforcement
        // services AddCommonFabric registers (FinancialTruthCascadeHandler).
        services.AddSingleton(new Cascades.CascadeDefinitionRegistry(Cascades.CascadeDefinitions.All()));
        services.AddSingleton<Cascades.DomainCascadeHandler>();
        services.AddSingleton<Cascades.FinancialTruthCascadeHandler>(sp => new Cascades.FinancialTruthCascadeHandler(
            sp.GetRequiredService<Cascades.DomainCascadeHandler>(),
            sp,
            sp.GetService<TruthMesh.TruthGraph>()));
        services.AddSingleton<Cascades.ICascadeStageHandler>(sp => sp.GetRequiredService<Cascades.FinancialTruthCascadeHandler>());

        // The engine resolves ICascadeStore at activation — fail closed if the
        // host never wired durable persistence rather than silently run on memory.
        services.AddSingleton<Cascades.CascadeEngine>(sp => new Cascades.CascadeEngine(
            sp.GetRequiredService<Cascades.ICascadeStore>(),
            sp.GetRequiredService<Cascades.ICascadeStageHandler>()));

        // QUEST Hyperledger Quantum — spec-backed registry, diagnostics,
        // declared-feed converter and sealed settlement-slip artifacts.
        // Fail-closed on a missing/invalid spec; no fabricated registries.
        services.AddSingleton<Services.QuestHyperledgerQuantumService>();

        // OMEGAOMEGA end-state evaluator — stateless; evaluates the canonical
        // catalogue (OmegaCapabilityCatalogue) against presented evidence and
        // never declares convergence on incomplete criteria.
        services.AddSingleton<EndState.OmegaOmegaEvaluator>();

        // Desired State Manifest subsystem — the real implementation behind
        // the "desired-state-manifest" dependency declared by Ω01 and Ω07.
        // Deliberately NOT in the IOmegaCapabilityService enumerable: the
        // certified registry is exactly Ω01–Ω20 and the DSM is a dependency
        // those capabilities consume, not a numbered capability itself. It
        // still honours the IOmegaCapabilityService probe contract so it can
        // self-verify wherever it is resolved.
        services.AddSingleton<DesiredState.DesiredStateEvaluator>();

        return services;
    }
}

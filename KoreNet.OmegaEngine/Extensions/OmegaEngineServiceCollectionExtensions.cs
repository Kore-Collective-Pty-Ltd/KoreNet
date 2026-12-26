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
    /// All ninety-four certifiable Omega capability services — the Ω01–Ω20
    /// canonical register, the Tier-20 functional requirements, Tiers Ω21–Ω50
    /// and the Advanced register ΩA01–ΩA34.
    /// Each probes itself deterministically; capabilities wired to the live
    /// registry (Nexus, Singularity, Resonance, Omniscience) resolve their view
    /// from the registered set.
    /// </summary>
    public static IServiceCollection AddOmegaCapabilities(this IServiceCollection services)
    {
        services.AddSingleton<IOmegaCapabilityService, OmegaTranscendentalService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaUltraService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCelestialService>();
        services.AddSingleton<OmegaPrimeService>();
        services.AddSingleton<IOmegaCapabilityService>(sp => sp.GetRequiredService<OmegaPrimeService>());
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
        // Tier-20 functional requirements — each backs its own catalogue entry.
        services.AddSingleton<IOmegaCapabilityService, OmegaAutonomyService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaIntelligenceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaTrustService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSecurityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaGovernanceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaLedgerService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSettlementService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaLiquidityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaOrchestrationService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAssuranceService>();
        // Tier-30 (Ω21–Ω30).
        services.AddSingleton<IOmegaCapabilityService, OmegaFabricService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaEdgeService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaGatewayService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaWalletService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaPipelineService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSentinelCapabilityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaWorkflowService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaIdentityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaBusinessService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCertificationService>();
        // Tier-40 (Ω31–Ω40).
        services.AddSingleton<IOmegaCapabilityService, OmegaTruthService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaRipplesService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaHarmonicsService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaMergeService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaBankFactoryService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaNodesService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaControlService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaConfigService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaDeployService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaStressService>();
        // Tier-50 (Ω41–Ω50).
        services.AddSingleton<IOmegaCapabilityService, OmegaDigitalTwinService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCausalityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaPredictService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaFinalityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaRecoveryService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCommerceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAcademyService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAuditService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSynchronyService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaEvolutionService>();
        // Advanced register (ΩA01–ΩA17; ΩA18–ΩA34 continue after the Infinity services).
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedCelestialService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedTranscendentalService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAbsoluteService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaOmniVisionService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedResonanceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaHorizonService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedSingularityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSovereignService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaRegenesisService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedEternalService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaMetamorphosisService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCoherenceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaVanguardService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaQuorumService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaOmegaCapabilityService>();
        services.AddSingleton<OmegaInfinityService>();
        services.AddSingleton<IOmegaCapabilityService>(sp => sp.GetRequiredService<OmegaInfinityService>());
        services.AddSingleton<IOmegaCapabilityService, OmegaInfinityPrimeService>();
        // Advanced register continuation (ΩA18–ΩA34).
        services.AddSingleton<IOmegaCapabilityService, OmegaFederationService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaMemoryService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCommandService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaTopologyService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaEnterpriseService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaQuantumService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAiService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaBlockchainService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaFinancialEngineeringService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaGlobalComplianceService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaAdvancedSecurityService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaPredictiveAnalyticsService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCrossChainService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaSupremeService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCreditService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaCollateralService>();
        services.AddSingleton<IOmegaCapabilityService, OmegaExposureService>();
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
        // Stage chain: FinancialTruthCascadeHandler owns money-claiming stages
        // (validated by the scoped FTE services); FamilyCascadeHandlers owns the
        // remaining families' stages with real logic over the resolved payload
        // (MeshCustody/JubileeWorkflow/policy checks); DomainCascadeHandler is
        // the final fallback and fails closed on unimplemented stages.
        services.AddSingleton<Cascades.ICascadePayloadResolver>(sp =>
            new Cascades.FilePayloadResolver(
                sp.GetService<Microsoft.Extensions.Configuration.IConfiguration>()
                    ?["Omega:Cascades:PayloadDirectory"] ?? "config/cascade-payloads"));
        services.AddSingleton<Cascades.FamilyCascadeHandlers>(sp =>
            new Cascades.FamilyCascadeHandlers(
                sp.GetRequiredService<Cascades.ICascadePayloadResolver>(),
                sp.GetRequiredService<Cascades.DomainCascadeHandler>()));
        services.AddSingleton<Cascades.FinancialTruthCascadeHandler>(sp =>
            new Cascades.FinancialTruthCascadeHandler(sp, sp.GetRequiredService<Cascades.FamilyCascadeHandlers>()));
        services.AddSingleton<Cascades.ICascadeStageHandler>(sp => sp.GetRequiredService<Cascades.FinancialTruthCascadeHandler>());

        // The engine resolves ICascadeStore at activation — fail closed if the
        // host never wired durable persistence rather than silently run on memory.
        services.AddSingleton<Cascades.CascadeEngine>(sp => new Cascades.CascadeEngine(
            sp.GetRequiredService<Cascades.ICascadeStore>(),
            sp.GetRequiredService<Cascades.ICascadeStageHandler>()));

        // OMEGAOMEGA end-state evaluator — stateless; evaluates the canonical
        // catalogue (OmegaCapabilityCatalogue) against presented evidence and
        // never declares convergence on incomplete criteria.
        services.AddSingleton<EndState.OmegaOmegaEvaluator>();

        // QUEST Hyperledger Quantum — spec-backed registry, diagnostics,
        // declared-feed converter and sealed settlement-slip artifacts.
        // Fail-closed on a missing/invalid spec; no fabricated registries.
        services.AddSingleton<Services.QuestHyperledgerQuantumService>();

        // DSM subsystem — concrete singleton, deliberately outside the
        // IOmegaCapabilityService enumerable (registry stays exactly Ω01–Ω20)
        // but injected by the desired-state endpoints and live-feed worker.
        services.AddSingleton<DesiredState.DesiredStateEvaluator>();

        // Cascade ripple graph — built once from the validated definition
        // registry; read-only fan-out computation for cascade-of-cascades.
        services.AddSingleton(sp => new Cascades.RippleGraph(
            sp.GetRequiredService<Cascades.CascadeDefinitionRegistry>().All));

        // Omega777 shared stores — findings and instruction journal are
        // estate-shared singletons; mandate usage is scoped per mandate at
        // enforcement time. Control services (gate, enforcer, activation,
        // monitor, dispatcher) are composed by the host with its configured
        // sources and signers — never with inferred defaults.
        services.AddSingleton<Omega777.IRouteFindingStore, Omega777.InMemoryRouteFindingStore>();
        services.AddSingleton<Omega777.IInstructionJournal, Omega777.InMemoryInstructionJournal>();

        // OMEGA-03 live runtime — metrics feed, dependency-aware scheduler and
        // chaos-evidence assessor. The metrics feed binds to
        // Omega:Ultra:MetricsEndpoint only when configured; otherwise
        // NullLiveMetricsFeed reports every metric Unmeasured (honest absence,
        // never a fabricated number). Chaos evidence comes from
        // Omega:Chaos:EvidenceDirectory (default config/chaos-experiments) —
        // recorded experiment results only.
        services.AddSingleton<Engines.ILiveMetricsFeed>(sp =>
        {
            var ep = sp.GetService<Microsoft.Extensions.Configuration.IConfiguration>()
                ?["Omega:Ultra:MetricsEndpoint"];
            return string.IsNullOrWhiteSpace(ep)
                ? new Engines.NullLiveMetricsFeed()
                : new Engines.HttpMetricsFeed(
                    sp.GetRequiredService<IHttpClientFactory>().CreateClient(), ep);
        });
        services.AddSingleton<Engines.LiveMetricsAssessor>();
        services.AddSingleton<Engines.WorkloadScheduler>();
        services.AddSingleton<Engines.IChaosEvidenceFeed>(sp =>
            new Engines.FileChaosEvidenceFeed(
                sp.GetService<Microsoft.Extensions.Configuration.IConfiguration>()
                    ?["Omega:Chaos:EvidenceDirectory"] ?? "config/chaos-experiments"));
        services.AddSingleton<Engines.ChaosResilienceAssessor>();

        return services;
    }
}

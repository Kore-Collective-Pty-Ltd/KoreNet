using KoreOrchestrator.Module.Services;
using KoreOrchestrator.Module.Services.Implementations;
using Common.Fabric.SettlementTruth;
using ControlPlaneEvents;
using FleetToolsClient;
using SovereignEnvelope;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreOrchestrator.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreOrchestratorServices(
        this IServiceCollection services,
        IConfiguration config)
    {
        // Preflight typed HTTP clients
        services.AddHttpClient<PraetorHttpClient>(c =>
            c.BaseAddress = new Uri(config["Praetor:BaseUrl"] ?? "http://kore-praetor"));
        services.AddHttpClient<AegisHttpClient>(c =>
            c.BaseAddress = new Uri(config["Aegis:BaseUrl"] ?? "http://kore-aegis"));
        services.AddHttpClient<VeritasHttpClient>(c =>
            c.BaseAddress = new Uri(config["Veritas:BaseUrl"] ?? "http://kore-veritas"));
        services.AddScoped<IOrchestratorPreflightService, OrchestratorPreflightService>();

        services.AddHttpClient("MetricsClient");
        services.AddHttpClient("KoreNetService");
        services.AddSingleton<IMonitoringService, MonitoringService>();

        // Core cross-module integrations (required by Enhanced + Omega orchestrators when hosted in KoreNet.API)
        services.AddScoped<IRouterIntegrationService, RouterIntegrationService>();
        services.AddScoped<IOracleIntegrationService, OracleIntegrationService>();
        services.AddScoped<ISettlementIntegrationService, SettlementIntegrationService>();
        services.AddScoped<IEscrowIntegrationService, EscrowIntegrationService>();
        services.AddScoped<IAIIntegrationService, AIIntegrationService>();
        services.AddScoped<IPersonaValidationService, PersonaValidationService>();
        services.AddScoped<IKIPWorkflowService, KIPWorkflowService>();
        services.AddScoped<IReportPackGenerationService, ReportPackGenerationService>();

        services.AddScoped<IOmniversalOrchestrationService, EnhancedOmniversalOrchestrationService>();
        services.AddSingleton<IOmegaMasterControlPlane, OmegaMasterControlPlane>();
        services.AddScoped<IOmegaOmegaPrimeInfinityOrchestrationService, OmegaOmegaPrimeInfinityOrchestrationService>();
        services.AddScoped<IGenesisOrchestrationService, GenesisOrchestrationService>();

        services.AddSingleton<IGlobalPassportIntegrationService, GlobalPassportIntegrationService>();
        services.AddSingleton<ISymbolicIntegrationService, SymbolicIntegrationService>();
        services.AddSingleton<IQuestIntegrationService, QuestIntegrationService>();
        services.AddSingleton<IOneKoreIntegrationService, OneKoreIntegrationService>();
        services.AddSingleton<IKoreHQIntegrationService, KoreHQIntegrationService>();
        services.AddSingleton<IKESFIntegrationService, KESFIntegrationService>();
        services.AddSingleton<IPortalIntegrationService, PortalIntegrationService>();
        services.AddSingleton<IITTIntegrationService, ITTIntegrationService>();
        services.AddSingleton<IReleaseIntegrationService, ReleaseIntegrationService>();
        services.AddSingleton<IMASSIntegrationService, MASSIntegrationService>();
        services.AddSingleton<ISaharaSandsIntegrationService, SaharaSandsIntegrationService>();
        services.AddSingleton<IRRRIntegrationService, RRRIntegrationService>();
        services.AddSingleton<IGetBackIntegrationService, GetBackIntegrationService>();
        services.AddSingleton<IAfriCommodityNexusIntegrationService, AfriCommodityNexusIntegrationService>();

        services.AddSingleton<IKoreNationIntegrationService, KoreNationIntegrationService>();
        services.AddSingleton<IKoreSocietyIntegrationService, KoreSocietyIntegrationService>();
        services.AddSingleton<ITreasuryIntegrationService, TreasuryIntegrationService>();
        services.AddSingleton<IGovernanceIntegrationService, GovernanceIntegrationService>();
        services.AddSingleton<IComplianceIntegrationService, ComplianceIntegrationService>();
        services.AddSingleton<IKoreNowIntegrationService, KoreNowIntegrationService>();
        services.AddSingleton<IKorePulseIntegrationService, KorePulseIntegrationService>();
        services.AddSingleton<IKoreGuardIntegrationService, KoreGuardIntegrationService>();
        services.AddSingleton<IWatchdogIntegrationService, WatchdogIntegrationService>();
        services.AddSingleton<IKoreDoctorIntegrationService, KoreDoctorIntegrationService>();
        services.AddSingleton<IApiKoreMeshIntegrationService, ApiKoreMeshIntegrationService>();
        services.AddSingleton<IGlobalMeshIntegrationService, GlobalMeshIntegrationService>();

        services.AddSingleton<ISwiftIntegrationService, SwiftIntegrationService>();
        services.AddSingleton<ISwiftComIntegrationService, SwiftComIntegrationService>();
        services.AddSingleton<IPaystackIntegrationService, PaystackIntegrationService>();

        services.AddSingleton<ICommonwealthReserveTreasuryService, CommonwealthReserveTreasuryService>();

        services.AddSingleton<ITreasuryHubOrchestrationService, TreasuryHubOrchestrationService>();

        services.AddSingleton<IOmegaCelestialPortalService, OmegaCelestialPortalService>();

        services.AddSingleton<IULLIntegrationService, ULLIntegrationService>();

        services.AddHttpClient("EscrowSmartContract", client => client.Timeout = TimeSpan.FromSeconds(30));
        services.AddSingleton<IEscrowSmartContractService, EscrowSmartContractService>();

        services.AddHttpClient("KoreIntegration", client => client.Timeout = TimeSpan.FromSeconds(30));
        services.AddSingleton<ISniffSniffService, SniffSniffService>();
        services.AddSingleton<IHummingbirdService, HummingbirdService>();
        services.AddSingleton<IKoreAIService, KoreAIService>();
        services.AddSingleton<IDevinAIService, DevinAIService>();
        services.AddSingleton<INvidiaAIFoundryService, NvidiaAIFoundryService>();
        services.AddSingleton<ISentinelPersonaService, SentinelPersonaService>();
        services.AddSingleton<IComprehensiveSettlementOrchestrator, ComprehensiveSettlementOrchestratorService>();

        services.AddHttpClient("NostroReconSettlementOrchestrator",
            client => client.Timeout = TimeSpan.FromSeconds(30));
        services.AddSingleton<INostroReconSettlementOrchestrator, NostroReconSettlementOrchestrator>();

        // Register services needed by KIPWorkflowService → FinalPackPdfService dependency chain
        services.AddScoped<IFinalPackPdfService, FinalPackPdfService>();
        services.AddScoped<ICreditDebitLedgerService, CreditDebitLedgerService>();
        services.AddScoped<IPersonaIntegrationService, PersonaIntegrationService>();

        // KIPWorkflowService + EscrowService consume the shared settlement service;
        // all of its ctor deps are resolvable in this host (AddCommonFabric /
        // AddUniversalLiquidityLedger). Registered here rather than via
        // AddSurvivableFinancialOS, which requires KoreNet.API-only dependencies.
        services.AddScoped<Common.Fabric.Services.IUniversalSettlementService,
            Common.Fabric.Services.UniversalSettlementService>();

        // PASA rail execution — thin HTTP host (same pattern as KoreNet.API's
        // PasaRailExecutionServiceHost); fails closed when a gateway is unconfigured.
        services.AddHttpClient<IPasaRailExecutionService,
            Infrastructure.PasaRailExecutionServiceHost>(c =>
            c.Timeout = TimeSpan.FromSeconds(30));

        // UETR Search — consumed as optional cross-module dependency by many modules.
        // Registered under both the module-local and the shared KoreNet.Messaging
        // abstraction so in-process composed consumers resolve the local impl.
        services.AddScoped<KoreOrchestratorUetrSearchService>();
        services.AddScoped<IKoreOrchestratorUetrSearchService>(sp => sp.GetRequiredService<KoreOrchestratorUetrSearchService>());
        services.AddScoped<KoreNet.Messaging.Abstractions.IKoreOrchestratorUetrSearchService>(sp => sp.GetRequiredService<KoreOrchestratorUetrSearchService>());

        return services;
    }
}

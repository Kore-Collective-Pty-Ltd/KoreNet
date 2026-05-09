using KoreOrchestrator.Module.Services;
using KoreOrchestrator.Module.Services.Implementations;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.DependencyInjection;

namespace KoreOrchestrator.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreOrchestratorServices(this IServiceCollection services)
    {
        services.AddHttpClient("MetricsClient");
        services.AddHttpClient("KoreNetService");
        services.AddSingleton<IMonitoringService, MonitoringService>();
        services.AddSingleton<IOmniversalOrchestrationService, EnhancedOmniversalOrchestrationService>();
        
        services.AddSingleton<IOmegaOmegaPrimeInfinityOrchestrationService, OmegaOmegaPrimeInfinityOrchestrationService>();
        
        services.AddSingleton<IGenesisOrchestrationService, GenesisOrchestrationService>();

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

        services.AddHttpClient("NostroReconSettlementOrchestrator");
        services.AddSingleton<INostroReconSettlementOrchestrator, NostroReconSettlementOrchestrator>();

        // Register services needed by KIPWorkflowService → FinalPackPdfService dependency chain
        services.AddScoped<IFinalPackPdfService, FinalPackPdfService>();
        services.AddScoped<ICreditDebitLedgerService, CreditDebitLedgerService>();
        services.AddScoped<IPersonaIntegrationService, PersonaIntegrationService>();

        // UETR Search — consumed as optional cross-module dependency by many modules
        services.AddScoped<IKoreOrchestratorUetrSearchService, KoreOrchestratorUetrSearchService>();

        return services;
    }
}

using CoreBanking.Connectors.Module;
using KORS.GoLive.Module.Services;
using MessagingRail.Adapters.Module;
using Microsoft.Extensions.DependencyInjection;

namespace KORS.GoLive.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKorsGoLive(this IServiceCollection services)
    {
        // Register upstream modules
        services.AddCoreBankingConnectors();
        services.AddMessagingRailAdapters();

        // Register Go-Live services (Sections 1-16)
        services.AddHttpClient<SystemValidationService>();
        services.AddScoped<ISystemValidationService, SystemValidationService>();

        services.AddHttpClient<InstitutionalAuthorityService>();
        services.AddScoped<IInstitutionalAuthorityService, InstitutionalAuthorityService>();

        services.AddHttpClient<GlobalTransactionDiscoveryService>();
        services.AddScoped<IGlobalTransactionDiscoveryService, GlobalTransactionDiscoveryService>();

        services.AddHttpClient<GlobalCorrelationGraphService>();
        services.AddScoped<IGlobalCorrelationGraphService, GlobalCorrelationGraphService>();

        services.AddHttpClient<GenesisRerunService>();
        services.AddScoped<IGenesisRerunService, GenesisRerunService>();

        services.AddHttpClient<CanonicalLedgerMergeService>();
        services.AddScoped<ICanonicalLedgerMergeService, CanonicalLedgerMergeService>();

        services.AddHttpClient<LedgerRemediationService>();
        services.AddScoped<ILedgerRemediationService, LedgerRemediationService>();

        services.AddHttpClient<GlobalPaymentRecoveryService>();
        services.AddScoped<IGlobalPaymentRecoveryService, GlobalPaymentRecoveryService>();

        services.AddHttpClient<BankArtifactAutomationService>();
        services.AddScoped<IBankArtifactAutomationService, BankArtifactAutomationService>();

        services.AddScoped<IParityValidationService, ParityValidationService>();

        services.AddHttpClient<CorridorActivationService>();
        services.AddScoped<ICorridorActivationService, CorridorActivationService>();

        services.AddHttpClient<PermanentMonitoringService>();
        services.AddScoped<IPermanentMonitoringService, PermanentMonitoringService>();

        services.AddHttpClient<AutonomousControlHandoverService>();
        services.AddScoped<IAutonomousControlHandoverService, AutonomousControlHandoverService>();

        services.AddHttpClient<GoLiveReportService>();
        services.AddScoped<IGoLiveReportService, GoLiveReportService>();

        // Master orchestrator
        services.AddScoped<IGoLiveOrchestrator, GoLiveOrchestrator>();

        return services;
    }
}

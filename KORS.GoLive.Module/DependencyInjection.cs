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
        services.AddScoped<ISystemValidationService>(sp => sp.GetRequiredService<SystemValidationService>());

        services.AddHttpClient<InstitutionalAuthorityService>();
        services.AddScoped<IInstitutionalAuthorityService>(sp => sp.GetRequiredService<InstitutionalAuthorityService>());

        services.AddHttpClient<GlobalTransactionDiscoveryService>();
        services.AddScoped<IGlobalTransactionDiscoveryService>(sp => sp.GetRequiredService<GlobalTransactionDiscoveryService>());

        services.AddHttpClient<GlobalCorrelationGraphService>();
        services.AddScoped<IGlobalCorrelationGraphService>(sp => sp.GetRequiredService<GlobalCorrelationGraphService>());

        services.AddHttpClient<GenesisRerunService>();
        services.AddScoped<IGenesisRerunService>(sp => sp.GetRequiredService<GenesisRerunService>());

        services.AddHttpClient<CanonicalLedgerMergeService>();
        services.AddScoped<ICanonicalLedgerMergeService>(sp => sp.GetRequiredService<CanonicalLedgerMergeService>());

        services.AddHttpClient<LedgerRemediationService>();
        services.AddScoped<ILedgerRemediationService>(sp => sp.GetRequiredService<LedgerRemediationService>());

        services.AddHttpClient<GlobalPaymentRecoveryService>();
        services.AddScoped<IGlobalPaymentRecoveryService>(sp => sp.GetRequiredService<GlobalPaymentRecoveryService>());

        services.AddHttpClient<BankArtifactAutomationService>();
        services.AddScoped<IBankArtifactAutomationService>(sp => sp.GetRequiredService<BankArtifactAutomationService>());

        services.AddScoped<IParityValidationService, ParityValidationService>();

        services.AddHttpClient<CorridorActivationService>();
        services.AddScoped<ICorridorActivationService>(sp => sp.GetRequiredService<CorridorActivationService>());

        services.AddHttpClient<PermanentMonitoringService>();
        services.AddScoped<IPermanentMonitoringService>(sp => sp.GetRequiredService<PermanentMonitoringService>());

        services.AddHttpClient<AutonomousControlHandoverService>();
        services.AddScoped<IAutonomousControlHandoverService>(sp => sp.GetRequiredService<AutonomousControlHandoverService>());

        services.AddHttpClient<GoLiveReportService>();
        services.AddScoped<IGoLiveReportService>(sp => sp.GetRequiredService<GoLiveReportService>());

        // Master orchestrator
        services.AddScoped<IGoLiveOrchestrator, GoLiveOrchestrator>();

        return services;
    }
}

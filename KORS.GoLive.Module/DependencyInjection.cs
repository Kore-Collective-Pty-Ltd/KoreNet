using Common.Fabric.Services.Sentinel;
using CoreBanking.Connectors.Module;
using KoreNet.Messaging.Extensions;
using KORS.GoLive.Module.Services;
using MessagingRail.Adapters.Module;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KORS.GoLive.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKorsGoLive(this IServiceCollection services, IConfiguration configuration)
    {
        // Register IMemoryCache for byte-level caching (graph, profiles, etc.)
        services.AddMemoryCache();

        // Register upstream modules
        services.AddCoreBankingConnectors(configuration);
        services.AddMessagingRailAdapters(configuration);

        // Register the service-to-service JWT auth handler
        services.AddTransient<ServiceJwtDelegatingHandler>();

        // Register Go-Live services (Sections 1-16)
        // All HttpClients use ServiceJwtDelegatingHandler to attach JWT tokens
        // for authenticated service-to-service calls.
        services.AddHttpClient<SystemValidationService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<ISystemValidationService>(sp => sp.GetRequiredService<SystemValidationService>());

        // InstitutionalAuthorityService uses BicDirectoryRegistry in-memory — no HTTP needed
        services.AddScoped<IInstitutionalAuthorityService, InstitutionalAuthorityService>();

        services.AddHttpClient<GlobalTransactionDiscoveryService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGlobalTransactionDiscoveryService>(sp => sp.GetRequiredService<GlobalTransactionDiscoveryService>());

        // GlobalCorrelationGraphService uses BicDirectoryRegistry in-memory — no HTTP needed
        services.AddScoped<IGlobalCorrelationGraphService, GlobalCorrelationGraphService>();

        services.AddHttpClient<GenesisRerunService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGenesisRerunService>(sp => sp.GetRequiredService<GenesisRerunService>());

        services.AddHttpClient<CanonicalLedgerMergeService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<ICanonicalLedgerMergeService>(sp => sp.GetRequiredService<CanonicalLedgerMergeService>());

        services.AddHttpClient<LedgerRemediationService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<ILedgerRemediationService>(sp => sp.GetRequiredService<LedgerRemediationService>());

        services.AddHttpClient<GlobalPaymentRecoveryService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGlobalPaymentRecoveryService>(sp => sp.GetRequiredService<GlobalPaymentRecoveryService>());

        services.AddHttpClient<BankArtifactAutomationService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IBankArtifactAutomationService>(sp => sp.GetRequiredService<BankArtifactAutomationService>());

        services.AddScoped<IParityValidationService, ParityValidationService>();

        services.AddHttpClient<CorridorActivationService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<ICorridorActivationService>(sp => sp.GetRequiredService<CorridorActivationService>());

        services.AddHttpClient<PermanentMonitoringService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IPermanentMonitoringService>(sp => sp.GetRequiredService<PermanentMonitoringService>());

        services.AddHttpClient<AutonomousControlHandoverService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IAutonomousControlHandoverService>(sp => sp.GetRequiredService<AutonomousControlHandoverService>());

        services.AddHttpClient<GoLiveReportService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGoLiveReportService>(sp => sp.GetRequiredService<GoLiveReportService>());

        // Force Local Posting service (reconciled with Section 10 global sweep)
        services.AddForceLocalPostingServices();

        // LICK / UV / Service Bus / Graph API integration services
        services.AddScoped<IGoLiveLickIntegrationService, GoLiveLickIntegrationService>();
        services.AddScoped<IGoLiveUvIntegrationService, GoLiveUvIntegrationService>();
        services.AddScoped<IGoLiveServiceBusIntegrationService, GoLiveServiceBusIntegrationService>();
        services.AddScoped<IGoLiveGraphApiIntegrationService, GoLiveGraphApiIntegrationService>();
        services.AddScoped<IGoLiveCrossValidationService, GoLiveCrossValidationService>();
        services.AddSingleton<IGoLiveExecutionRegistry, GoLiveExecutionRegistry>();

        // Global BIC bank deployment + entity merge + orchestration
        services.AddHttpClient<GlobalBankDeploymentService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGlobalBankDeploymentService>(sp => sp.GetRequiredService<GlobalBankDeploymentService>());

        services.AddHttpClient<GlobalEntityMergeService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGlobalEntityMergeService>(sp => sp.GetRequiredService<GlobalEntityMergeService>());

        services.AddHttpClient<GlobalOrchestrationService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<IGlobalOrchestrationService>(sp => sp.GetRequiredService<GlobalOrchestrationService>());

        // Master orchestrator
        services.AddScoped<IGoLiveOrchestrator, GoLiveOrchestrator>();

        // KORS UETR Search — wired to EventBus, Graph API, Transaction Store, and cross-service adapters
        services.AddHttpClient<KORSUetrSearchService>()
            .AddHttpMessageHandler<ServiceJwtDelegatingHandler>();
        services.AddScoped<KoreNet.Messaging.Abstractions.IKORSUetrSearchService>(sp => sp.GetRequiredService<KORSUetrSearchService>());

        // KoreOrchestrator UETR Search — remote client so the optional
        // IKoreOrchestratorUetrSearchService cross-search dependency resolves standalone.
        services.AddKoreOrchestratorUetrSearchClient(configuration);

        return services;
    }
}

using KoreNet.PreGenesisReadiness.Application.Services;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.PreGenesisReadiness.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddPreGenesisReadinessApplication(this IServiceCollection services)
    {
        // Register all 22 domain validators
        services.AddScoped<IReadinessValidator, InstitutionOnboardingValidator>();
        services.AddScoped<IReadinessValidator, SignatoryAuthorityValidator>();
        services.AddScoped<IReadinessValidator, AccountIssuanceValidator>();
        services.AddScoped<IReadinessValidator, AccountNumberRegistrationValidator>();
        services.AddScoped<IReadinessValidator, TreasuryTopologyValidator>();
        services.AddScoped<IReadinessValidator, VaultTopologyValidator>();
        services.AddScoped<IReadinessValidator, VaultHydrationValidator>();
        services.AddScoped<IReadinessValidator, CorridorReadinessValidator>();
        services.AddScoped<IReadinessValidator, CorrespondentLinkageValidator>();
        services.AddScoped<IReadinessValidator, ToggleDependencyValidator>();
        services.AddScoped<IReadinessValidator, LedgerIntegrityValidator>();
        services.AddScoped<IReadinessValidator, LedgerMergePreconditionValidator>();
        services.AddScoped<IReadinessValidator, ReconciliationReadinessValidator>();
        services.AddScoped<IReadinessValidator, PaymentRemediationValidator>();
        services.AddScoped<IReadinessValidator, ApiReadinessValidator>();
        services.AddScoped<IReadinessValidator, BackgroundWorkerReadinessValidator>();
        services.AddScoped<IReadinessValidator, PostgreSqlReadinessValidator>();
        services.AddScoped<IReadinessValidator, AzureInfrastructureValidator>();
        services.AddScoped<IReadinessValidator, KeyVaultSecretReadinessValidator>();
        services.AddScoped<IReadinessValidator, TelemetryObservabilityValidator>();
        services.AddScoped<IReadinessValidator, SecurityAccessControlValidator>();
        services.AddScoped<IReadinessValidator, GoLiveControlValidator>();

        // Register services
        services.AddScoped<IReadinessScoringEngine, ReadinessScoringEngine>();
        services.AddScoped<IRemediationEngine, RemediationEngine>();
        services.AddScoped<IReadinessOrchestrator, ReadinessOrchestrator>();
        services.AddScoped<IReadinessReportGenerator, ReadinessReportGenerator>();

        return services;
    }
}

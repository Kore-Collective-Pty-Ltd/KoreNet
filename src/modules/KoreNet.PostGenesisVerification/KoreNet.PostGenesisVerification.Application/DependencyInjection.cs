using KoreNet.PostGenesisVerification.Application.Services;
using KoreNet.PostGenesisVerification.Application.Verifiers;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.PostGenesisVerification.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddPostGenesisVerificationApplication(this IServiceCollection services)
    {
        // Register all 18 section verifiers
        services.AddScoped<ISectionVerifier, V01_GenesisExecutionValidationVerifier>();
        services.AddScoped<ISectionVerifier, V02_GlobalLedgerMergeVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V03_GlobalLedgerSyncVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V04_TreasurySystemVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V05_VaultHydrationVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V06_CorridorActivationVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V07_AccountStructureVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V08_SignatoryAuthorityVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V09_PaymentReconciliationVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V10_LedgerIntegrityScanVerifier>();
        services.AddScoped<ISectionVerifier, V11_PostgreSqlHealthVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V12_AzureManagedServicesVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V13_ApiHealthVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V14_WorkerSystemVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V15_ObservabilityVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V16_GlobalTopologyVerificationVerifier>();
        services.AddScoped<ISectionVerifier, V17_FinalStatusCalculationVerifier>();
        services.AddScoped<ISectionVerifier, V18_FinalOutputReportVerifier>();

        // Register orchestrator
        services.AddScoped<IVerificationOrchestrator, VerificationOrchestrator>();

        return services;
    }
}

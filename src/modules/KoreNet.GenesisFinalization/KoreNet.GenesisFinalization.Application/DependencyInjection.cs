using KoreNet.GenesisFinalization.Application.Executors;
using KoreNet.GenesisFinalization.Application.Services;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.GenesisFinalization.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddGenesisFinalizationApplication(this IServiceCollection services)
    {
        // Register all 18 section executors
        services.AddScoped<ISectionExecutor, S01_InstitutionRegistrationExecutor>();
        services.AddScoped<ISectionExecutor, S02_SignatoryAuthorityExecutor>();
        services.AddScoped<ISectionExecutor, S03_AccountStructureExecutor>();
        services.AddScoped<ISectionExecutor, S04_TreasuryStructureExecutor>();
        services.AddScoped<ISectionExecutor, S05_VaultTopologyExecutor>();
        services.AddScoped<ISectionExecutor, S06_CorrespondentCorridorExecutor>();
        services.AddScoped<ISectionExecutor, S07_ToggleControlExecutor>();
        services.AddScoped<ISectionExecutor, S08_VaultHydrationExecutor>();
        services.AddScoped<ISectionExecutor, S09_TreasuryLiquidityRoutingExecutor>();
        services.AddScoped<ISectionExecutor, S10_CorridorActivationExecutor>();
        services.AddScoped<ISectionExecutor, S11_GlobalVaultTopologyUpdateExecutor>();
        services.AddScoped<ISectionExecutor, S12_PaymentRemediationExecutor>();
        services.AddScoped<ISectionExecutor, S13_LedgerReconciliationExecutor>();
        services.AddScoped<ISectionExecutor, S14_GlobalLedgerMergeExecutor>();
        services.AddScoped<ISectionExecutor, S15_PermanentLedgerSyncExecutor>();
        services.AddScoped<ISectionExecutor, S16_TopologyGraphUpdateExecutor>();
        services.AddScoped<ISectionExecutor, S17_ReadinessValidationExecutor>();
        services.AddScoped<ISectionExecutor, S18_FinalReportExecutor>();

        // Register services
        services.AddScoped<IGenesisOrchestrator, GenesisOrchestrator>();
        services.AddScoped<IGenesisReportGenerator, GenesisReportGenerator>();

        return services;
    }
}

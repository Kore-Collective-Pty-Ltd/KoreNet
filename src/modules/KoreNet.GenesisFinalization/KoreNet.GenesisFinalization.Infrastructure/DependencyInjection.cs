using KoreNet.Config.Services;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using KoreNet.GenesisFinalization.Infrastructure.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Common.Persistence;

namespace KoreNet.GenesisFinalization.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddGenesisFinalizationInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("GenesisDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            // The umbrella charts inject ConnectionStrings__PostgresConnection.
            ?? configuration.GetConnectionString("PostgresConnection")
            ?? configuration.GetValue<string>("Data:PostgresConnectionString")
            ?? throw new InvalidOperationException("A connection string named 'GenesisDb', 'DefaultConnection', 'PostgresConnection', or config key 'Data:PostgresConnectionString' is required for Genesis Finalization.");

        services.AddDbContext<GenesisDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "genesis_core");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "genesis_core");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
            });
        });

        // Register BankProfileRegistry for S01 institution registration
        services.AddSingleton<IBankProfileRegistry>(sp =>
            new BankProfileRegistry(logger: sp.GetService<Microsoft.Extensions.Logging.ILogger<BankProfileRegistry>>()));

        // Register repositories
        services.AddScoped<IGenesisRunRepository, GenesisRunRepository>();
        services.AddScoped<IGenesisSectionResultRepository, GenesisSectionResultRepository>();
        services.AddScoped<IInstitutionRepository, InstitutionRepository>();
        services.AddScoped<ISignatoryRepository, SignatoryRepository>();
        services.AddScoped<IAccountRepository, AccountRepository>();
        services.AddScoped<ITreasuryProfileRepository, TreasuryProfileRepository>();
        services.AddScoped<IVaultRepository, VaultRepository>();
        services.AddScoped<ICorridorRepository, CorridorRepository>();
        services.AddScoped<IToggleRepository, ToggleRepository>();
        services.AddScoped<IVaultHydrationEventRepository, VaultHydrationEventRepository>();
        services.AddScoped<ILiquidityRouteRepository, LiquidityRouteRepository>();
        services.AddScoped<ILedgerMergeJobRepository, LedgerMergeJobRepository>();
        services.AddScoped<ILedgerSyncEventRepository, LedgerSyncEventRepository>();
        services.AddScoped<ITopologyGraphEntryRepository, TopologyGraphEntryRepository>();
        services.AddScoped<IPaymentRemediationTaskRepository, PaymentRemediationTaskRepository>();
        services.AddScoped<IGenesisAuditRepository, GenesisAuditRepository>();
        services.AddScoped<IGenesisReportRepository, GenesisReportRepository>();

        services.AddScoped<IGenesisLedgerEvidence, Evidence.ShadowLedgerEvidenceProvider>();

        return services;
    }
}

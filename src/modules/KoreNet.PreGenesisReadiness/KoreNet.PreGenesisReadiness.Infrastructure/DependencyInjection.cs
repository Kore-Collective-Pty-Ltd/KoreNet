using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using KoreNet.PreGenesisReadiness.Infrastructure.Probes;
using KoreNet.PreGenesisReadiness.Infrastructure.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Common.Persistence;

namespace KoreNet.PreGenesisReadiness.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddPreGenesisReadinessInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = NonEmpty(configuration.GetConnectionString("ReadinessDb"))
            ?? NonEmpty(configuration.GetConnectionString("DefaultConnection"))
            ?? NonEmpty(configuration.GetConnectionString("FabricDb"))
            ?? NonEmpty(configuration.GetConnectionString("KoreNetDb"))
            ?? NonEmpty(configuration.GetValue<string>("Data:PostgresConnectionString"))
            ?? throw new InvalidOperationException(
                "A connection string named 'ReadinessDb', 'DefaultConnection', 'FabricDb', 'KoreNetDb', " +
                "or config key 'Data:PostgresConnectionString' is required for Pre-Genesis Readiness.");

        services.AddDbContext<ReadinessDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "readiness_core");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "readiness_core");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
            });
        });

        // Register repositories
        services.AddScoped<IReadinessRunRepository, ReadinessRunRepository>();
        services.AddScoped<IReadinessCheckResultRepository, ReadinessCheckResultRepository>();
        services.AddScoped<IDomainReadinessResultRepository, DomainReadinessResultRepository>();
        services.AddScoped<IReadinessAuditRepository, ReadinessAuditRepository>();
        services.AddScoped<IRemediationRecordRepository, RemediationRecordRepository>();
        services.AddScoped<IReadinessExceptionRepository, ReadinessExceptionRepository>();
        services.AddScoped<IReadinessReportRepository, ReadinessReportRepository>();

        services.AddScoped<NpgsqlReadinessFactProbe>();
        services.AddScoped<IReadinessFactProbe>(sp => sp.GetRequiredService<NpgsqlReadinessFactProbe>());
        services.AddScoped<IMigrationIntegrityProbe>(sp => sp.GetRequiredService<NpgsqlReadinessFactProbe>());

        return services;
    }

    private static string? NonEmpty(string? value) =>
        string.IsNullOrWhiteSpace(value) || value.StartsWith("${") || value.StartsWith("#{")
            ? null
            : value;
}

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
            ?? NonEmpty(configuration.GetValue<string>("Data:SqlConnectionString"))
            ?? throw new InvalidOperationException(
                "A connection string named 'ReadinessDb', 'DefaultConnection', 'FabricDb', 'KoreNetDb', " +
                "or config key 'Data:SqlConnectionString' is required for Pre-Genesis Readiness.");

        services.AddDbContext<ReadinessDbContext>(options =>
        {
            options.UseKoreDb(connectionString, configuration, sqlserver: sqlOptions =>
            {
                sqlOptions.MigrationsHistoryTable("__ef_migrations_history", "readiness_core");
                sqlOptions.EnableRetryOnFailure(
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

        services.AddScoped<SqlReadinessFactProbe>();
        services.AddScoped<IReadinessFactProbe>(sp => sp.GetRequiredService<SqlReadinessFactProbe>());
        services.AddScoped<IMigrationIntegrityProbe>(sp => sp.GetRequiredService<SqlReadinessFactProbe>());

        return services;
    }

    private static string? NonEmpty(string? value) =>
        string.IsNullOrWhiteSpace(value) || value.StartsWith("${") || value.StartsWith("#{")
            ? null
            : value;
}

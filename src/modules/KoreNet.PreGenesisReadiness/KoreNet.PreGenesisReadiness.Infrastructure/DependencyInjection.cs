using KoreNet.PreGenesisReadiness.Core.Interfaces;
using KoreNet.PreGenesisReadiness.Infrastructure.Persistence;
using KoreNet.PreGenesisReadiness.Infrastructure.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.PreGenesisReadiness.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddPreGenesisReadinessInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("ReadinessDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            ?? configuration.GetValue<string>("Data:PostgresConnectionString")
            ?? throw new InvalidOperationException("A connection string named 'ReadinessDb', 'DefaultConnection', or config key 'Data:PostgresConnectionString' is required for Pre-Genesis Readiness.");

        services.AddDbContext<ReadinessDbContext>(options =>
        {
            options.UseNpgsql(connectionString, npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "readiness_core");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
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

        return services;
    }
}

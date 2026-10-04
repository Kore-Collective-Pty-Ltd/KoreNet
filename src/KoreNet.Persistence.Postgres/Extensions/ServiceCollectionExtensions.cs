using KoreNet.Persistence.Postgres.Interceptors;
using KoreNet.Persistence.Postgres.MultiTenancy;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;

namespace KoreNet.Persistence.Postgres.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddKoreNetPostgres<TContext>(
        this IServiceCollection services,
        IConfiguration configuration,
        string connectionStringName = "PostgresConnection",
        string? schemaName = null)
        where TContext : DbContext
    {
        services.AddSingleton<ITenantContextAccessor, TenantContextAccessor>();
        services.AddScoped<AuditInterceptor>();
        services.AddScoped<DomainEventInterceptor>();

        var connectionString = configuration.GetConnectionString(connectionStringName)
            ?? configuration[$"Persistence:Postgres:{connectionStringName}"]
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING");

        if (string.IsNullOrEmpty(connectionString))
        {
            throw new InvalidOperationException(
                $"PostgreSQL connection string '{connectionStringName}' not found. " +
                "Configure via ConnectionStrings section, Persistence:Postgres section, or POSTGRES_CONNECTION_STRING env var.");
        }

        services.AddDbContext<TContext>((sp, options) =>
        {
            var auditInterceptor = sp.GetRequiredService<AuditInterceptor>();
            var domainEventInterceptor = sp.GetRequiredService<DomainEventInterceptor>();

            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", schemaName ?? "public");
                npgsqlOptions.CommandTimeout(30);
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 3,
                    maxRetryDelay: TimeSpan.FromSeconds(10),
                    errorCodesToAdd: null);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", schemaName ?? "public");
                npgsqlOptions.CommandTimeout(30);
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 3,
                    maxRetryDelay: TimeSpan.FromSeconds(10),
                    errorNumbersToAdd: null);
            });

            options.AddInterceptors(auditInterceptor, domainEventInterceptor);

            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT");
            if (env == "Development")
            {
                options.EnableSensitiveDataLogging();
                options.EnableDetailedErrors();
            }
        });

        return services;
    }

    public static IServiceCollection AddKoreNetPostgresHealthCheck<TContext>(
        this IServiceCollection services,
        string name = "postgres")
        where TContext : DbContext
    {
        services.AddHealthChecks()
            .AddDbContextCheck<TContext>(name, tags: new[] { "ready", "db" });

        return services;
    }
}

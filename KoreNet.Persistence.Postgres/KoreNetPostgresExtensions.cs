using KoreNet.Persistence.Postgres.Conventions;
using KoreNet.Persistence.Postgres.Interceptors;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;

namespace KoreNet.Persistence.Postgres;

public static class KoreNetPostgresExtensions
{
    public static IServiceCollection AddKoreNetPostgres<TContext>(
        this IServiceCollection services,
        IConfiguration configuration,
        string connectionStringKey = "DefaultConnection",
        string? migrationsAssembly = null,
        string? migrationsHistoryTable = null,
        string? migrationsHistorySchema = null,
        bool enableTenantEnforcement = true,
        bool enableAuditStamping = true) where TContext : DbContext
    {
        var connectionString = ResolveConnectionString(configuration, connectionStringKey);

        services.AddDbContext<TContext>((serviceProvider, options) =>
        {
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
                npgsqlOptions.CommandTimeout(60);

                if (!string.IsNullOrEmpty(migrationsAssembly))
                    npgsqlOptions.MigrationsAssembly(migrationsAssembly);

                if (!string.IsNullOrEmpty(migrationsHistoryTable))
                    npgsqlOptions.MigrationsHistoryTable(migrationsHistoryTable, migrationsHistorySchema);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
                npgsqlOptions.CommandTimeout(60);

                if (!string.IsNullOrEmpty(migrationsAssembly))
                    npgsqlOptions.MigrationsAssembly(migrationsAssembly);

                if (!string.IsNullOrEmpty(migrationsHistoryTable))
                    npgsqlOptions.MigrationsHistoryTable(migrationsHistoryTable, migrationsHistorySchema);
            });

            if (enableTenantEnforcement)
            {
                var loggerFactory = serviceProvider.GetService<ILoggerFactory>();
                if (loggerFactory != null)
                {
                    var tenantLogger = loggerFactory.CreateLogger<TenantEnforcementInterceptor>();
                    options.AddInterceptors(new TenantEnforcementInterceptor(tenantLogger));
                }
            }

            if (enableAuditStamping)
            {
                options.AddInterceptors(new AuditStampingInterceptor());
            }
        });

        return services;
    }

    public static IServiceCollection AddKoreNetPostgresHealthCheck<TContext>(
        this IServiceCollection services,
        string name = "postgres") where TContext : DbContext
    {
        services.AddHealthChecks()
            .Add(new HealthCheckRegistration(
                name,
                sp => new PostgresHealthCheck<TContext>(sp.GetRequiredService<IServiceScopeFactory>()),
                failureStatus: HealthStatus.Unhealthy,
                tags: ["db", "postgres", "ready"]));
        return services;
    }

    public static IServiceCollection AddKoreNetDbMigrator<TContext>(
        this IServiceCollection services) where TContext : DbContext
    {
        services.AddHostedService<DbMigratorHostedService<TContext>>();
        return services;
    }

    public static string ResolveConnectionString(
        IConfiguration configuration,
        string connectionStringKey = "DefaultConnection")
    {
        var connectionString = configuration.GetConnectionString(connectionStringKey);

        if (string.IsNullOrWhiteSpace(connectionString)
            || connectionString.StartsWith("${")
            || connectionString.StartsWith("#{"))
        {
            connectionString = Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable($"ConnectionStrings__{connectionStringKey}");
        }

        if (string.IsNullOrWhiteSpace(connectionString))
        {
            var pgHost = Environment.GetEnvironmentVariable("POSTGRES_HOST")
                ?? configuration["POSTGRES_HOST"]
                ?? "korenetprog.postgres.database.azure.com";
            var pgPort = Environment.GetEnvironmentVariable("POSTGRES_PORT")
                ?? configuration["POSTGRES_PORT"]
                ?? "5432";
            var pgDb = Environment.GetEnvironmentVariable("POSTGRES_DB")
                ?? configuration["POSTGRES_DB"]
                ?? "korenet_fabric";
            var pgUser = Environment.GetEnvironmentVariable("POSTGRES_USER")
                ?? configuration["POSTGRES_USER"]
                ?? "bryanadmin";
            var pgPassword = Environment.GetEnvironmentVariable("POSTGRES_PASSWORD")
                ?? configuration["POSTGRES_PASSWORD"];
            var pgSslMode = Environment.GetEnvironmentVariable("POSTGRES_SSLMODE")
                ?? configuration["POSTGRES_SSLMODE"]
                ?? "Require";

            if (!string.IsNullOrEmpty(pgPassword))
            {
                connectionString = $"Host={pgHost};Port={pgPort};Database={pgDb};Username={pgUser};Password={pgPassword};SSL Mode={pgSslMode};Trust Server Certificate=true";
            }
        }

        return connectionString
            ?? throw new InvalidOperationException(
                $"[DB-CONNECTION] PostgreSQL connection string not found. " +
                $"Set ConnectionStrings:{connectionStringKey} in appsettings, " +
                $"or set POSTGRES_HOST/POSTGRES_DB/POSTGRES_USER/POSTGRES_PASSWORD environment variables. " +
                $"Format: Host=<server>;Database=<db>;Username=<user>;Password=<pass>;SSL Mode=Require");
    }

    public static void ApplyKoreNetConventions(this ModelBuilder modelBuilder)
    {
        modelBuilder.ApplySnakeCaseNaming();
    }
}

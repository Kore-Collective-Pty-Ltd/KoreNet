using KoreNet.Persistence.SqlServer.Interceptors;
using KoreNet.Persistence.SqlServer.MultiTenancy;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Persistence.SqlServer.Extensions;

public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Registers a DbContext bound to SQL Server / Azure SQL with the KoreNet
    /// cross-cutting substrate: tenant context, audit + domain-event + tenant
    /// enforcement interceptors, retry and timeout policy.
    /// Mirror of <c>AddKoreNetPostgres&lt;TContext&gt;</c> — same semantics,
    /// Microsoft.EntityFrameworkCore.SqlServer provider.
    /// </summary>
    public static IServiceCollection AddKoreNetSqlServer<TContext>(
        this IServiceCollection services,
        IConfiguration configuration,
        string connectionStringName = "SqlServerConnection",
        string? schemaName = null,
        Action<SqlServerPersistenceOptions>? configure = null)
        where TContext : DbContext
    {
        var opts = new SqlServerPersistenceOptions();
        configure?.Invoke(opts);

        services.AddSingleton<ITenantContextAccessor, TenantContextAccessor>();
        services.AddScoped<AuditInterceptor>();
        services.AddScoped<DomainEventInterceptor>();
        services.AddScoped<AuditStampingInterceptor>();
        services.AddScoped<TenantEnforcementInterceptor>();

        var connectionString =
            configuration.GetConnectionString(connectionStringName)
            ?? configuration[$"Persistence:SqlServer:{connectionStringName}"]
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("FABRIC_SQL_CONNECTION_STRING")
            ?? (string.IsNullOrEmpty(opts.ConnectionString) ? null : opts.ConnectionString);

        if (string.IsNullOrEmpty(connectionString))
        {
            throw new InvalidOperationException(
                $"SQL Server connection string '{connectionStringName}' not found. " +
                "Configure via ConnectionStrings section, Persistence:SqlServer section, " +
                "KORENET_SQL_CONNECTION_STRING / AZURE_SQL_CONNECTION_STRING / " +
                "SQLSERVER_CONNECTION_STRING env var, or SqlServerPersistenceOptions.ConnectionString.");
        }

        services.AddDbContext<TContext>((sp, options) =>
        {
            var interceptors = new List<Microsoft.EntityFrameworkCore.Diagnostics.IInterceptor>
            {
                sp.GetRequiredService<AuditInterceptor>(),
                sp.GetRequiredService<DomainEventInterceptor>(),
            };
            if (opts.EnableAuditStamping)
                interceptors.Add(sp.GetRequiredService<AuditStampingInterceptor>());
            if (opts.EnableTenantEnforcement)
                interceptors.Add(sp.GetRequiredService<TenantEnforcementInterceptor>());

            options.UseSqlServer(connectionString, sql =>
            {
                sql.MigrationsHistoryTable(
                    opts.MigrationsHistoryTable ?? "__ef_migrations_history",
                    opts.MigrationsHistorySchema ?? schemaName ?? "dbo");
                if (opts.MigrationsAssembly is not null)
                    sql.MigrationsAssembly(opts.MigrationsAssembly);
                sql.CommandTimeout(opts.CommandTimeoutSeconds);
                sql.EnableRetryOnFailure(
                    maxRetryCount: opts.MaxRetryCount,
                    maxRetryDelay: TimeSpan.FromSeconds(opts.MaxRetryDelaySeconds),
                    errorNumbersToAdd: null);
            });

            options.AddInterceptors(interceptors.ToArray());

            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT");
            if (env == "Development")
            {
                options.EnableSensitiveDataLogging();
                options.EnableDetailedErrors();
            }
        });

        return services;
    }

    /// <summary>
    /// Registers <see cref="SqlServerHealthCheck{TContext}"/> under the given
    /// name. Mirror of <c>AddKoreNetPostgresHealthCheck&lt;TContext&gt;</c>.
    /// </summary>
    public static IServiceCollection AddKoreNetSqlServerHealthCheck<TContext>(
        this IServiceCollection services,
        string name = "sqlserver")
        where TContext : DbContext
    {
        services.AddHealthChecks()
            .AddCheck<SqlServerHealthCheck<TContext>>(name, tags: new[] { "ready", "db" });

        return services;
    }
}

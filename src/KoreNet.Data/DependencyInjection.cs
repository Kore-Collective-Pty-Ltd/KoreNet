using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Data.Repositories;
using KoreNet.Common.Persistence;

namespace KoreNet.Data
{
    /// <summary>
    /// Extension methods for registering KoreNet.Data services with dependency injection.
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds KoreNet Ledger data services to the service collection.
        /// </summary>
        /// <param name="services">The service collection.</param>
        /// <param name="configuration">The configuration.</param>
        /// <returns>The service collection for chaining.</returns>
        public static IServiceCollection AddKoreNetLedgerData(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            // Priority order for connection string:
            // 1. SQL_CONNECTION_STRING environment variable (unified across all services)
            // 2. ConnectionStrings:KoreNetLedger from configuration
            // 3. KoreNetLedger:ConnectionString from configuration
            // 4. Azure PostgreSQL (always use managed services)
            var connectionString = Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
                ?? configuration.GetConnectionString("KoreNetLedger")
                ?? configuration["KoreNetLedger:ConnectionString"]
                ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_ledger;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD")};SSL Mode=Require;Trust Server Certificate=true";

            services.AddDbContext<KoreNetLedgerDbContext>(options =>
            {
                options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorCodesToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                    npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger");
                }, sqlserver: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorNumbersToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                    npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger");
                });
            });

            // Register Unit of Work
            services.AddScoped<IUnitOfWork, UnitOfWork>();

            return services;
        }

        /// <summary>
        /// Adds KoreNet Ledger data services with a custom connection string.
        /// </summary>
        /// <param name="services">The service collection.</param>
        /// <param name="connectionString">The database connection string.</param>
        /// <returns>The service collection for chaining.</returns>
        public static IServiceCollection AddKoreNetLedgerData(
            this IServiceCollection services,
            string connectionString)
        {
            services.AddDbContext<KoreNetLedgerDbContext>(options =>
            {
                options.UseKoreDb(connectionString, cfg: null, npgsql: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorCodesToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                    npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger");
                }, sqlserver: npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorNumbersToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                    npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "ledger");
                });
            });

            // Register Unit of Work
            services.AddScoped<IUnitOfWork, UnitOfWork>();

            return services;
        }

        /// <summary>
        /// Adds KoreNet Ledger data services with custom DbContext options.
        /// </summary>
        /// <param name="services">The service collection.</param>
        /// <param name="optionsAction">Action to configure DbContext options.</param>
        /// <returns>The service collection for chaining.</returns>
        public static IServiceCollection AddKoreNetLedgerData(
            this IServiceCollection services,
            Action<DbContextOptionsBuilder> optionsAction)
        {
            services.AddDbContext<KoreNetLedgerDbContext>(optionsAction);

            // Register Unit of Work
            services.AddScoped<IUnitOfWork, UnitOfWork>();

            return services;
        }
    }
}

using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.EntityFrameworkCore;
using KoreReconcile.Core.Models;
using KoreReconcile.Core.StateMachine;
using KoreReconcile.Core.Validation;
using KoreReconcile.Data;
using KoreReconcile.Data.Repositories;
using KoreReconcile.Services.Connectors;
using KoreReconcile.Services.Workers;

namespace KoreReconcile.Services
{
    /// <summary>
    /// Extension methods for registering KoreReconcile services with dependency injection.
    /// </summary>
    public static class ServiceCollectionExtensions
    {
        /// <summary>
        /// Adds all KoreReconcile services to the service collection.
        /// </summary>
        public static IServiceCollection AddKoreReconcileServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddKoreReconcileCore();
            services.AddKoreReconcileData(configuration);
            services.AddKoreReconcileConnectors(configuration);
            services.AddKoreReconcileWorkers(configuration);

            return services;
        }

        /// <summary>
        /// Adds KoreReconcile core services (validators, state machine, etc.).
        /// </summary>
        public static IServiceCollection AddKoreReconcileCore(this IServiceCollection services)
        {
            services.AddSingleton<IUetrValidator, UetrValidator>();
            services.AddSingleton<IReconcileStateMachine, ReconcileStateMachine>();
            services.AddSingleton<IEscalationInstructionGenerator, EscalationInstructionGenerator>();

            return services;
        }

        /// <summary>
        /// Adds KoreReconcile data services (DbContext, repositories).
        /// </summary>
        public static IServiceCollection AddKoreReconcileData(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            var connectionString = configuration.GetConnectionString("ReconcileDb") 
                ?? configuration.GetConnectionString("DefaultConnection");

            if (!string.IsNullOrEmpty(connectionString))
            {
                services.AddDbContext<ReconcileDbContext>(options =>
                    options.UseNpgsql(connectionString, npgsqlOptions =>
                    {
                        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "reconcile");
                        npgsqlOptions.EnableRetryOnFailure(3);
                    }));
            }
            else
            {
                // Always use connection string from configuration or environment
                var azureConnectionString = configuration.GetConnectionString("ReconcileDb")
                    ?? Environment.GetEnvironmentVariable("RECONCILE_DB_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                    ?? throw new InvalidOperationException("ReconcileDb connection string is not configured.");
                services.AddDbContext<ReconcileDbContext>(options =>
                    options.UseNpgsql(azureConnectionString));
            }

            services.AddScoped<IReconcileTransactionRepository, ReconcileTransactionRepository>();
            services.AddScoped<IReconcileLegRepository, ReconcileLegRepository>();
            services.AddScoped<IReconcileEvidenceRepository, ReconcileEvidenceRepository>();
            services.AddScoped<IReconcilePollRunRepository, ReconcilePollRunRepository>();
            services.AddScoped<IReconcileIncidentRepository, ReconcileIncidentRepository>();
            services.AddScoped<IReconcileIncidentHistoryRepository, ReconcileIncidentHistoryRepository>();
            services.AddScoped<IDuplicateGuardRepository, DuplicateGuardRepository>();
            services.AddScoped<ICorridorConfigurationRepository, CorridorConfigurationRepository>();

            return services;
        }

        /// <summary>
        /// Adds KoreReconcile bank connectors.
        /// PRODUCTION ONLY - No mock connectors
        /// </summary>
        public static IServiceCollection AddKoreReconcileConnectors(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            var connectorsSection = configuration.GetSection("KoreReconcile:Connectors");

            // PRODUCTION: Configure real bank connectors only
            var bankConfigs = connectorsSection.GetSection("Banks").GetChildren();
            foreach (var bankConfig in bankConfigs)
            {
                var connectorConfig = new BankConnectorConfiguration();
                bankConfig.Bind(connectorConfig);

                if (connectorConfig.Enabled)
                {
                    services.AddHttpClient($"BankConnector_{connectorConfig.BankCode}", client =>
                    {
                        client.BaseAddress = new Uri(connectorConfig.BaseUrl);
                        client.Timeout = TimeSpan.FromSeconds(connectorConfig.TimeoutSeconds);
                    });
                }
            }

            return services;
        }

        /// <summary>
        /// Adds KoreReconcile background workers.
        /// </summary>
        public static IServiceCollection AddKoreReconcileWorkers(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<PollingWorkerConfiguration>(
                configuration.GetSection("KoreReconcile:Workers:Polling"));
            services.Configure<EscalationWorkerConfiguration>(
                configuration.GetSection("KoreReconcile:Workers:Escalation"));
            services.Configure<CleanupWorkerConfiguration>(
                configuration.GetSection("KoreReconcile:Workers:Cleanup"));

            var pollingEnabled = configuration.GetValue<bool>("KoreReconcile:Workers:Polling:Enabled", true);
            var escalationEnabled = configuration.GetValue<bool>("KoreReconcile:Workers:Escalation:Enabled", true);
            var cleanupEnabled = configuration.GetValue<bool>("KoreReconcile:Workers:Cleanup:Enabled", true);

            if (pollingEnabled)
            {
                services.AddHostedService<PollingWorker>();
            }

            if (escalationEnabled)
            {
                services.AddHttpClient("EscalationWorker");
                services.AddHostedService<EscalationWorker>();
            }

            if (cleanupEnabled)
            {
                services.AddHostedService<CleanupWorker>();
            }

            return services;
        }
    }
}

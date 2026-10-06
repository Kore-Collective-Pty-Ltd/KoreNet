using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.EntityFrameworkCore;
using KoreReconcile.Core.Models;
using KoreReconcile.Core.StateMachine;
using KoreReconcile.Core.Validation;
using KoreReconcile.Data;
using KoreReconcile.Data.Repositories;
using KoreReconcile.Services.Connectors;
using KoreReconcile.Services.Workers;
using KoreNet.Common.Persistence;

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
                    options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
                    {
                        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "reconcile");
                        npgsqlOptions.EnableRetryOnFailure(3);
                    }, sqlserver: npgsqlOptions =>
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
                    ?? KoreNet.Common.Persistence.KoreDb.ResolveConnectionString(configuration, "FabricSqlDb")
                    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                    ?? throw new InvalidOperationException("ReconcileDb connection string is not configured.");
                services.AddDbContext<ReconcileDbContext>(options =>
                    options.UseKoreDb(azureConnectionString, configuration));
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

            var bankConfigs = connectorsSection.GetSection("Banks").GetChildren();
            var enabledConfigs = new List<BankConnectorConfiguration>();
            var bankCodes = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var bankConfig in bankConfigs)
            {
                var connectorConfig = new BankConnectorConfiguration();
                bankConfig.Bind(connectorConfig);

                if (!connectorConfig.Enabled)
                    continue;

                var failures = new List<string>();
                if (!string.Equals(connectorConfig.AuthType, "None", StringComparison.Ordinal) ||
                    connectorConfig.ApiKeyHeader is not null || connectorConfig.ApiKeySecretName is not null ||
                    connectorConfig.BearerTokenSecretName is not null || connectorConfig.ClientIdSecretName is not null ||
                    connectorConfig.ClientSecretSecretName is not null || connectorConfig.CertificateSecretName is not null)
                    failures.Add("This connector registration requires explicit AuthType=None; configured provider authentication requires an implemented authentication adapter.");
                if (string.IsNullOrWhiteSpace(connectorConfig.ConnectorName) || connectorConfig.ConnectorName.Any(char.IsControl))
                    failures.Add("ConnectorName is required and must not contain control characters.");
                if (string.IsNullOrWhiteSpace(connectorConfig.BankCode) || connectorConfig.BankCode.Any(char.IsWhiteSpace) || connectorConfig.BankCode.Any(char.IsControl))
                    failures.Add("BankCode is required and must not contain whitespace or control characters.");
                if (!Uri.TryCreate(connectorConfig.BaseUrl, UriKind.Absolute, out var baseUri) ||
                    baseUri.Scheme != Uri.UriSchemeHttps || string.IsNullOrEmpty(baseUri.Host) ||
                    connectorConfig.BaseUrl.Contains('\\') || connectorConfig.BaseUrl.Any(char.IsControl) ||
                    connectorConfig.BaseUrl != connectorConfig.BaseUrl.Trim() ||
                    !string.IsNullOrEmpty(baseUri.UserInfo) || !string.IsNullOrEmpty(baseUri.Fragment) ||
                    !string.IsNullOrEmpty(baseUri.Query))
                {
                    failures.Add("BaseUrl must be an absolute HTTPS URL without credentials, query, fragment, or invalid characters.");
                }
                if (!bankCodes.Add(connectorConfig.BankCode) || services.Any(descriptor =>
                    descriptor.ServiceType == typeof(GenericHttpBankConnector) && descriptor.IsKeyedService &&
                    descriptor.ServiceKey is string existingCode &&
                    string.Equals(existingCode, connectorConfig.BankCode, StringComparison.OrdinalIgnoreCase)))
                    failures.Add("Enabled BankCode must be unique.");
                if (failures.Count > 0)
                    throw new OptionsValidationException(bankConfig.Path, typeof(BankConnectorConfiguration), failures);

                enabledConfigs.Add(connectorConfig);
            }

            foreach (var connectorConfig in enabledConfigs)
            {
                var clientName = $"BankConnector_{connectorConfig.BankCode}";
                services.AddHttpClient(clientName, client =>
                {
                    client.BaseAddress = new Uri(connectorConfig.BaseUrl);
                    client.Timeout = TimeSpan.FromSeconds(Math.Clamp(connectorConfig.TimeoutSeconds, 1, 300));
                }).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false });
                services.AddKeyedScoped<GenericHttpBankConnector>(connectorConfig.BankCode, (provider, _) =>
                    new GenericHttpBankConnector(
                        provider.GetRequiredService<IHttpClientFactory>().CreateClient(clientName),
                        Options.Create(connectorConfig),
                        provider.GetRequiredService<ILogger<GenericHttpBankConnector>>()));
            }

            var registeredCodes = services.Where(descriptor =>
                    descriptor.ServiceType == typeof(GenericHttpBankConnector) && descriptor.IsKeyedService && descriptor.ServiceKey is string)
                .Select(descriptor => (string)descriptor.ServiceKey!).ToArray();
            services.Replace(ServiceDescriptor.Scoped<BankConnectorRegistry>(provider =>
                new BankConnectorRegistry(registeredCodes.Select(bankCode =>
                    provider.GetRequiredKeyedService<GenericHttpBankConnector>(bankCode)))));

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

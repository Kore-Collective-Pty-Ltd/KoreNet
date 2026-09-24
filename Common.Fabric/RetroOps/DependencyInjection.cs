using System;
using Common.Fabric.Messaging;
using Common.Fabric.RetroOps.Comms;
using Common.Fabric.RetroOps.DLQ;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Hashing;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Observability;
using Common.Fabric.RetroOps.Orchestrator;
using Common.Fabric.RetroOps.Persistence;
using Common.Fabric.RetroOps.Resilience;
using Common.Fabric.RetroOps.Throttling;
using Common.Fabric.RetroOps.Watchdog;
using Microsoft.ApplicationInsights;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps
{
    public static class RetroOpsDependencyInjection
    {
        public static IServiceCollection AddRetroOps(this IServiceCollection services, IConfiguration configuration)
        {
            var retroOpsConfig = configuration.GetSection("RetroOps");

            var resilienceConfig = new ResilienceConfig();
            retroOpsConfig.GetSection("Resilience").Bind(resilienceConfig);
            services.AddSingleton(resilienceConfig);

            var throttleConfig = new ThrottleConfig();
            retroOpsConfig.GetSection("Throttle").Bind(throttleConfig);
            services.AddSingleton(throttleConfig);

            var watchdogConfig = new WatchdogConfig();
            retroOpsConfig.GetSection("Watchdog").Bind(watchdogConfig);
            services.AddSingleton(watchdogConfig);

            var alertConfig = new AlertConfig();
            retroOpsConfig.GetSection("Alerts").Bind(alertConfig);
            services.AddSingleton(alertConfig);

            var sqlConnectionString = retroOpsConfig["Sql:ConnectionString"];
            if (!string.IsNullOrEmpty(sqlConnectionString))
            {
                services.AddSingleton<IIdempotencyStore>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<SqlIdempotencyStore>>();
                    var store = new SqlIdempotencyStore(sqlConnectionString, logger);
                    store.EnsureTablesExistAsync().GetAwaiter().GetResult();
                    return store;
                });
            }
            else
            {
                throw new InvalidOperationException(
                    "RetroOps requires a PostgreSQL connection string for idempotency store. " +
                    "Configure RetroOps:Sql:ConnectionString.");
            }

            var dlqQueueName = retroOpsConfig["ServiceBus:DlqQueueName"] ?? "ops-retro-dlq";
            var dlqBasePath = retroOpsConfig["DLQ:BasePath"] ?? "/var/korenet/retro-ops/exceptions";

            // Use the centralised Workload-Identity-first factory.  Scoped to
            // the RetroOps:ServiceBus configuration section ONLY — the default
            // global env vars (AZURE_SERVICEBUS_CONNECTION_STRING, etc.) point
            // at the signal bus and must NOT be picked up for the RetroOps DLQ,
            // which has its own queue (ops-retro-dlq).  Falling through to the
            // signal-bus env vars would silently misroute DLQ writes — same
            // class of bug as the Slice G bond-namespace regression.
            //
            // RetroOps-scoped env vars are accepted via the explicit list.
            // When neither a managed FQDN nor a managed connection string is
            // resolved, the factory returns null and we fall back to the
            // file-backed DLQ writer (existing fail-soft behaviour).
            services.AddSingleton<IDlqWriter>(sp =>
            {
                var sbusLogger = sp.GetRequiredService<ILogger<ServiceBusDlqWriter>>();
                var client = ServiceBusClientFactory.Create(
                    configuration,
                    sbusLogger,
                    new ServiceBusClientFactoryOptions
                    {
                        ConfigurationSection = "RetroOps:ServiceBus",
                        ClientLabel = "retro-ops-dlq",
                        // Scoped FQDN env vars only — must NOT fall through to
                        // the signal-bus FQDN (SERVICE_BUS_NAMESPACE_FQDN /
                        // AZURE_SERVICEBUS_FQDN), which would silently route
                        // DLQ writes into the wrong namespace.
                        FqdnEnvVars = new[]
                        {
                            "RETRO_OPS_SERVICEBUS_NAMESPACE_FQDN",
                            "RETROOPS_SERVICEBUS_FQDN",
                        },
                        // Scoped connection-string env vars only.
                        ConnectionStringEnvVars = new[]
                        {
                            "RETRO_OPS_SERVICEBUS_CONNECTION_STRING",
                            "RETRO_OPS_SERVICE_BUS_CONNECTION_STRING",
                            "RETROOPS_SERVICEBUS_CONNECTION_STRING",
                            "RETROOPS_SERVICE_BUS_CONNECTION_STRING",
                        },
                    });

                if (client is not null)
                {
                    return new ServiceBusDlqWriter(client, dlqQueueName, sbusLogger);
                }

                var fileLogger = sp.GetRequiredService<ILogger<FileDlqWriter>>();
                return new FileDlqWriter(dlqBasePath, fileLogger);
            });

            services.AddSingleton<IExceptionQuarantine, ExceptionQuarantine>();

            services.AddSingleton<IConnectorResilience>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<PollyConnectorResilience>>();
                var config = sp.GetRequiredService<ResilienceConfig>();
                return new PollyConnectorResilience(logger, config);
            });

            services.AddSingleton<IRetryBudget>(sp => new RetryBudget(10));

            services.AddSingleton<IReceiptHasher, DeterministicReceiptHasher>();

            var keyVaultUrl = retroOpsConfig["KeyVault:Url"];
            var signingKeyName = retroOpsConfig["KeyVault:SigningKeyName"] ?? "retro-ops-signing-key";
            var localCertPath = retroOpsConfig["LocalCert:Path"];
            var localCertPassword = retroOpsConfig["LocalCert:Password"];

            if (!string.IsNullOrEmpty(keyVaultUrl))
            {
                services.AddSingleton<IReceiptSigner>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<KeyVaultReceiptSigner>>();
                    return new KeyVaultReceiptSigner(keyVaultUrl, signingKeyName, logger);
                });
            }
            else if (!string.IsNullOrEmpty(localCertPath))
            {
                services.AddSingleton<IReceiptSigner>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<LocalCertificateReceiptSigner>>();
                    return new LocalCertificateReceiptSigner(localCertPath, localCertPassword, logger);
                });
            }
            else
            {
                throw new InvalidOperationException(
                    "RetroOps requires either Key Vault or local certificate for receipt signing.");
            }

            services.AddSingleton<IReplayGuard, ReplayGuard>();

            var twoPersonRuleEnabled = retroOpsConfig.GetValue<bool>("TwoPersonRule:Enabled", false);
            services.AddSingleton<IOpsRunRepository>(sp =>
            {
                var repository = new PostgresOpsRunRepository(sqlConnectionString!);
                repository.EnsureTablesExistAsync().GetAwaiter().GetResult();
                return repository;
            });
            services.AddSingleton<IAccessControl>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<AccessControl>>();
                var opsRunRepository = sp.GetRequiredService<IOpsRunRepository>();
                return new AccessControl(logger, opsRunRepository, twoPersonRuleEnabled);
            });

            services.AddSingleton<IAlertSink, ConsoleAlertSink>();

            if (alertConfig.AppInsightsEnabled)
            {
                services.AddSingleton<IAlertSink>(sp =>
                {
                    var telemetryClient = sp.GetService<TelemetryClient>();
                    if (telemetryClient != null)
                    {
                        var logger = sp.GetRequiredService<ILogger<AppInsightsAlertSink>>();
                        return new AppInsightsAlertSink(telemetryClient, logger);
                    }
                    return sp.GetRequiredService<ConsoleAlertSink>();
                });
            }

            if (alertConfig.TeamsEnabled && !string.IsNullOrEmpty(alertConfig.TeamsWebhookUrl))
            {
                services.AddHttpClient<TeamsAlertSink>();
                services.AddSingleton<IAlertSink>(sp =>
                {
                    var httpClientFactory = sp.GetRequiredService<IHttpClientFactory>();
                    var httpClient = httpClientFactory.CreateClient(nameof(TeamsAlertSink));
                    var logger = sp.GetRequiredService<ILogger<TeamsAlertSink>>();
                    return new TeamsAlertSink(httpClient, alertConfig.TeamsWebhookUrl, logger);
                });
            }

            services.AddSingleton<IRetroOpsObservability>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<OpenTelemetryObservability>>();
                var alertSinks = sp.GetServices<IAlertSink>();
                var config = sp.GetRequiredService<AlertConfig>();
                return new OpenTelemetryObservability(logger, alertSinks, config);
            });

            services.AddSingleton<ICommsAutomation, CommsAutomation>();

            services.AddSingleton<IChannelThrottle>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<TokenBucketThrottle>>();
                var config = sp.GetRequiredService<ThrottleConfig>();
                return new TokenBucketThrottle(logger, config);
            });

            services.AddSingleton<ITransactionRepository>(sp =>
            {
                var repository = new PostgresTransactionRepository(sqlConnectionString!);
                repository.EnsureTablesExistAsync().GetAwaiter().GetResult();
                return repository;
            });

            services.AddSingleton<IOpsVisibilityWatchdog>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<OpsVisibilityWatchdog>>();
                var transactionRepository = sp.GetRequiredService<ITransactionRepository>();
                var idempotencyStore = sp.GetRequiredService<IIdempotencyStore>();
                var connectorResilience = sp.GetRequiredService<IConnectorResilience>();
                var dlqWriter = sp.GetRequiredService<IDlqWriter>();
                var observability = sp.GetRequiredService<IRetroOpsObservability>();
                var config = sp.GetRequiredService<WatchdogConfig>();
                return new OpsVisibilityWatchdog(
                    logger, transactionRepository, idempotencyStore,
                    connectorResilience, dlqWriter, observability, config);
            });

            if (watchdogConfig.Enabled)
            {
                services.AddHostedService(sp => (OpsVisibilityWatchdog)sp.GetRequiredService<IOpsVisibilityWatchdog>());
            }

            services.AddSingleton<IRetroOpsOrchestrator, RetroOpsOrchestrator>();

            return services;
        }
    }
}

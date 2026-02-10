using System;
using Common.Fabric.RetroOps.Comms;
using Common.Fabric.RetroOps.DLQ;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Hashing;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Observability;
using Common.Fabric.RetroOps.Orchestrator;
using Common.Fabric.RetroOps.Resilience;
using Common.Fabric.RetroOps.Throttling;
using Common.Fabric.RetroOps.Watchdog;
using Microsoft.ApplicationInsights;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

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

            var redisConnectionString = retroOpsConfig["Redis:ConnectionString"];
            var sqlConnectionString = retroOpsConfig["Sql:ConnectionString"];
            var useRedis = !string.IsNullOrEmpty(redisConnectionString);

            if (useRedis)
            {
                services.AddSingleton<IConnectionMultiplexer>(sp =>
                {
                    return ConnectionMultiplexer.Connect(redisConnectionString!);
                });

                services.AddSingleton<IIdempotencyStore>(sp =>
                {
                    var redis = sp.GetRequiredService<IConnectionMultiplexer>();
                    var logger = sp.GetRequiredService<ILogger<RedisIdempotencyStore>>();
                    var keyPrefix = retroOpsConfig["Redis:KeyPrefix"] ?? "retro-ops:idemp";
                    return new RedisIdempotencyStore(redis, logger, keyPrefix);
                });
            }
            else if (!string.IsNullOrEmpty(sqlConnectionString))
            {
                services.AddSingleton<IIdempotencyStore>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<SqlIdempotencyStore>>();
                    return new SqlIdempotencyStore(sqlConnectionString, logger);
                });
            }
            else
            {
                throw new InvalidOperationException(
                    "RetroOps requires either Redis or SQL connection string for idempotency store. " +
                    "In-memory only is not allowed in production.");
            }

            var serviceBusConnectionString = retroOpsConfig["ServiceBus:ConnectionString"];
            var dlqQueueName = retroOpsConfig["ServiceBus:DlqQueueName"] ?? "ops-retro-dlq";
            var dlqBasePath = retroOpsConfig["DLQ:BasePath"] ?? "/var/korenet/retro-ops/exceptions";

            if (!string.IsNullOrEmpty(serviceBusConnectionString))
            {
                services.AddSingleton<IDlqWriter>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<ServiceBusDlqWriter>>();
                    return new ServiceBusDlqWriter(serviceBusConnectionString, dlqQueueName, logger);
                });
            }
            else
            {
                services.AddSingleton<IDlqWriter>(sp =>
                {
                    var logger = sp.GetRequiredService<ILogger<FileDlqWriter>>();
                    return new FileDlqWriter(dlqBasePath, logger);
                });
            }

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
            services.AddSingleton<IOpsRunRepository, InMemoryOpsRunRepository>();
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

            services.AddSingleton<ITransactionRepository, InMemoryTransactionRepository>();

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

    public class InMemoryTransactionRepository : ITransactionRepository
    {
        public Task<List<RetroOpsTransaction>> GetStuckTransactionsAsync(
            DateTime olderThan,
            System.Threading.CancellationToken cancellationToken = default)
        {
            return Task.FromResult(new List<RetroOpsTransaction>());
        }

        public Task<RetroOpsTransaction?> GetTransactionAsync(
            string txId,
            System.Threading.CancellationToken cancellationToken = default)
        {
            return Task.FromResult<RetroOpsTransaction?>(null);
        }

        public Task UpdateTransactionStatusAsync(
            string txId,
            string status,
            string visibilityStatus,
            System.Threading.CancellationToken cancellationToken = default)
        {
            return Task.CompletedTask;
        }
    }
}

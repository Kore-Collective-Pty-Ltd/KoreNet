using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Logging;
using RailSync.Module.Controls;
using RailSync.Module.Evidence;
using RailSync.Module.Matching;
using RailSync.Module.Observability;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;
using RailSync.Module.StateMachine;
using StackExchange.Redis;

namespace RailSync.Module
{
    /// <summary>
    /// Dependency Injection setup for Rail Sync Module.
    /// Registers all services required for the Rail Sync + Matching + Reconciliation Control Plane.
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Add Rail Sync Module services to the service collection.
        /// </summary>
        public static IServiceCollection AddRailSyncModule(this IServiceCollection services)
        {
            // Core services
            services.AddSingleton<IRailSyncStateMachine, RailSyncStateMachine>();
            services.AddSingleton<IRailSyncMetrics, RailSyncMetrics>();
            services.AddSingleton<IRailSyncControls, RailSyncControls>();

            // Idempotency and dedupe
            services.AddScoped<IIdempotencyService, IdempotencyService>();

            // Matching engine
            services.AddScoped<IMatchingEngine, MatchingEngine>();

            // Reconciliation engine
            services.AddScoped<IReconciliationEngine, ReconciliationEngine>();

            // Break workflow
            services.AddScoped<IBreakWorkflowService, BreakWorkflowService>();

            // Reversal service
            services.AddScoped<IReversalService, ReversalService>();

            // Evidence bundle service
            services.AddScoped<IEvidenceBundleService, EvidenceBundleService>();

            services.AddScoped<IEscalationService, AzureServiceBusEscalationService>();

            services.AddHttpClient("SwiftGpi", (sp, client) =>
            {
                var config = sp.GetService<IConfiguration>();
                var gpiUrl = config?["SwiftGpi:ApiUrl"]
                    ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_URL");
                if (!string.IsNullOrWhiteSpace(gpiUrl))
                    client.BaseAddress = new Uri(gpiUrl.TrimEnd('/') + "/");
                client.Timeout = TimeSpan.FromSeconds(30);
            });
            services.AddScoped<ISwiftGpiExternalTracker, SwiftGpiExternalTracker>();

            // UETR Sync service
            services.AddScoped<IUetrSyncService, UetrSyncService>();

            // Ledger Sync service
            services.AddScoped<ILedgerSyncService, LedgerSyncService>();

            // Restriction Override service (soft locks, hard locks, blanket holds, etc.)
            services.AddScoped<IRestrictionOverrideService, RestrictionOverrideService>();

            // LICK service (Ledger Integrity Cryptographic Key) - all versions V1-V6
            services.AddScoped<ILickService, LickService>();

            // Universal Visibility (UV) service - APO pipeline
            //
            // Previously AddScoped → each request got a new service instance, but the
            // underlying caches (_visibilityRecords / _uetrToTransactionId / _auditTrail)
            // were static and therefore process-global. Registering as a Singleton is
            // semantically correct (state IS process-global) and means rehydration from
            // the persistent store runs exactly once per pod boot rather than being
            // gated by the static-Interlocked-flag on every request.
            //
            // UV persistent store: Redis-backed if IConnectionMultiplexer is already
            // registered by the host (e.g. via Common.Fabric.DependencyInjection or
            // PaymentFinality.Module); otherwise falls back to the NoOp store so
            // UV continues to work with in-memory-only state. TryAddSingleton means
            // we don't clobber a downstream override.
            services.TryAddSingleton<IUvPersistentStore>(sp =>
            {
                var redis = sp.GetService<IConnectionMultiplexer>();
                if (redis == null) return new NoOpUvPersistentStore();
                var logger = sp.GetRequiredService<ILogger<RedisUvPersistentStore>>();
                return new RedisUvPersistentStore(redis, logger);
            });
            services.AddSingleton<IUniversalVisibilityService, UniversalVisibilityService>();

            return services;
        }

        /// <summary>
        /// Add Rail Sync Module repositories to the service collection.
        /// These should be implemented using Entity Framework Core with FabricDbContext.
        /// </summary>
        public static IServiceCollection AddRailSyncRepositories(this IServiceCollection services)
        {
            // Repository implementations should be added here
            // These would typically be implemented in Fabric.Data project

            return services;
        }

        /// <summary>
        /// Add Rail Sync Module balance services to the service collection.
        /// These integrate with existing KoreNet ledger systems.
        /// </summary>
        public static IServiceCollection AddRailSyncBalanceServices(this IServiceCollection services)
        {
            // Balance service implementations should be added here
            // These would integrate with existing Nostro, GL, and Sub-ledger systems

            return services;
        }
    }

    public class AzureServiceBusEscalationService : IEscalationService
    {
        private readonly ILogger<AzureServiceBusEscalationService> _logger;
        private readonly string _connectionString;
        private readonly string _topicName;

        public AzureServiceBusEscalationService(ILogger<AzureServiceBusEscalationService> logger)
        {
            _logger = logger;
            _connectionString = Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                ?? throw new InvalidOperationException("AZURE_SERVICEBUS_CONNECTION_STRING environment variable is required for escalation service");
            _topicName = Environment.GetEnvironmentVariable("RAILSYNC_ESCALATION_TOPIC") ?? "railsync-escalations";
        }

        public async Task NotifyBreakCreatedAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            var message = new
            {
                EventType = "BreakCreated",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                Timestamp = DateTime.UtcNow
            };

            await PublishToServiceBusAsync(message, "break-created", cancellationToken);
            _logger.LogInformation(
                "Published break created event to Azure Service Bus: {BreakId} ({BreakType}), severity: {Severity}",
                breakEntity.BreakId, breakEntity.BreakType, breakEntity.Severity);
        }

        public async Task NotifyEscalationAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            string fromQueue,
            string toQueue,
            string reason,
            CancellationToken cancellationToken = default)
        {
            var message = new
            {
                EventType = "BreakEscalated",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                FromQueue = fromQueue,
                ToQueue = toQueue,
                Reason = reason,
                Timestamp = DateTime.UtcNow
            };

            await PublishToServiceBusAsync(message, "break-escalated", cancellationToken);
            _logger.LogWarning(
                "Published escalation event to Azure Service Bus: {BreakId} from {FromQueue} to {ToQueue}: {Reason}",
                breakEntity.BreakId, fromQueue, toQueue, reason);
        }

        public async Task NotifySlaBreachAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            var message = new
            {
                EventType = "SlaBreach",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                breakEntity.SlaDeadline,
                Timestamp = DateTime.UtcNow
            };

            await PublishToServiceBusAsync(message, "sla-breach", cancellationToken);
            _logger.LogError(
                "Published SLA breach event to Azure Service Bus: {BreakId} ({BreakType}), severity: {Severity}, deadline: {Deadline}",
                breakEntity.BreakId, breakEntity.BreakType, breakEntity.Severity, breakEntity.SlaDeadline);
        }

        private async Task PublishToServiceBusAsync(object message, string subject, CancellationToken cancellationToken)
        {
            try
            {
                var client = new Azure.Messaging.ServiceBus.ServiceBusClient(_connectionString);
                await using var sender = client.CreateSender(_topicName);
                var jsonBody = System.Text.Json.JsonSerializer.Serialize(message);
                var sbMessage = new Azure.Messaging.ServiceBus.ServiceBusMessage(jsonBody)
                {
                    Subject = subject,
                    ContentType = "application/json"
                };
                await sender.SendMessageAsync(sbMessage, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish {Subject} event to Azure Service Bus topic {Topic}", subject, _topicName);
                throw;
            }
        }
    }
}

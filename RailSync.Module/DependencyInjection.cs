using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using RailSync.Module.Controls;
using RailSync.Module.Evidence;
using RailSync.Module.Matching;
using RailSync.Module.Observability;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;
using RailSync.Module.StateMachine;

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

            // Escalation service (placeholder - implement based on Azure Service Bus)
            services.AddScoped<IEscalationService, DefaultEscalationService>();

            // UETR Sync service
            services.AddScoped<IUetrSyncService, UetrSyncService>();

            // Ledger Sync service
            services.AddScoped<ILedgerSyncService, LedgerSyncService>();

            // Restriction Override service (soft locks, hard locks, blanket holds, etc.)
            services.AddScoped<IRestrictionOverrideService, RestrictionOverrideService>();

            // LICK service (Ledger Integrity Cryptographic Key) - all versions V1-V6
            services.AddScoped<ILickService, LickService>();

            // Universal Visibility (UV) service - APO pipeline
            services.AddScoped<IUniversalVisibilityService, UniversalVisibilityService>();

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

    public class DefaultEscalationService : IEscalationService, IAsyncDisposable
    {
        private readonly ILogger<DefaultEscalationService> _logger;
        private readonly ServiceBusClient? _client;
        private readonly ServiceBusSender? _sender;
        private readonly bool _isConnected;

        public DefaultEscalationService(ILogger<DefaultEscalationService> logger, IConfiguration configuration)
        {
            _logger = logger;

            var connectionString = configuration["ServiceBus:ConnectionString"]
                ?? configuration["MessageBus:ServiceBusConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            if (!string.IsNullOrEmpty(connectionString))
            {
                _client = new ServiceBusClient(connectionString);
                _sender = _client.CreateSender("korenet.railsync.escalations");
                _isConnected = true;
                _logger.LogInformation("RailSync EscalationService connected to Azure Service Bus");
            }
            else
            {
                _logger.LogWarning("RailSync EscalationService: SERVICEBUS_CONNECTION_STRING not configured");
                _isConnected = false;
            }
        }

        public async Task NotifyBreakCreatedAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            _logger.LogWarning(
                "Break created notification: {BreakId} ({BreakType}), severity: {Severity}",
                breakEntity.BreakId, breakEntity.BreakType, breakEntity.Severity);

            var payload = new
            {
                EventType = "BreakCreated",
                Timestamp = DateTime.UtcNow,
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                breakEntity.PaymentId,
                breakEntity.KoreId,
                breakEntity.ExpectedAmount,
                breakEntity.ActualAmount,
                breakEntity.AmountVariance,
                breakEntity.Currency,
                breakEntity.OwnerQueue,
                breakEntity.SlaDeadline
            };

            await PublishToServiceBusAsync("BreakCreated", breakEntity.BreakId, payload, cancellationToken);
        }

        public async Task NotifyEscalationAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            string fromQueue, string toQueue, string reason,
            CancellationToken cancellationToken = default)
        {
            _logger.LogWarning(
                "Break escalation: {BreakId} from {FromQueue} to {ToQueue}: {Reason}",
                breakEntity.BreakId, fromQueue, toQueue, reason);

            var payload = new
            {
                EventType = "BreakEscalated",
                Timestamp = DateTime.UtcNow,
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                FromQueue = fromQueue,
                ToQueue = toQueue,
                Reason = reason,
                breakEntity.EscalationCount,
                breakEntity.SlaDeadline,
                breakEntity.SlaBreached
            };

            await PublishToServiceBusAsync("BreakEscalated", breakEntity.BreakId, payload, cancellationToken);
        }

        public async Task NotifySlaBreachAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            _logger.LogError(
                "SLA breach: {BreakId} ({BreakType}), severity: {Severity}, deadline: {Deadline}",
                breakEntity.BreakId, breakEntity.BreakType, breakEntity.Severity, breakEntity.SlaDeadline);

            var payload = new
            {
                EventType = "SlaBreached",
                Timestamp = DateTime.UtcNow,
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                breakEntity.SlaDeadline,
                breakEntity.SlaBreachedAt,
                breakEntity.OwnerQueue,
                breakEntity.EscalationCount,
                breakEntity.ExpectedAmount,
                breakEntity.ActualAmount,
                breakEntity.Currency
            };

            await PublishToServiceBusAsync("SlaBreached", breakEntity.BreakId, payload, cancellationToken);
        }

        private async Task PublishToServiceBusAsync(string eventType, string breakId, object payload, CancellationToken ct)
        {
            if (!_isConnected || _sender == null)
            {
                _logger.LogError("RailSync EscalationService: Service Bus not connected - escalation {EventType} for {BreakId} cannot be delivered", eventType, breakId);
                throw new InvalidOperationException(
                    $"Azure Service Bus not configured. Set SERVICEBUS_CONNECTION_STRING to enable escalation delivery. " +
                    $"Event: {eventType}, BreakId: {breakId}");
            }

            var body = JsonSerializer.Serialize(payload);
            var message = new ServiceBusMessage(body)
            {
                MessageId = $"RAILSYNC-{eventType}-{breakId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Subject = $"RailSync.{eventType}",
                ContentType = "application/json",
                CorrelationId = breakId
            };
            message.ApplicationProperties["EventType"] = eventType;
            message.ApplicationProperties["BreakId"] = breakId;
            message.ApplicationProperties["Source"] = "RailSync.Module";

            await _sender.SendMessageAsync(message, ct);
            _logger.LogInformation("RailSync escalation published: {EventType} for {BreakId}", eventType, breakId);
        }

        public async ValueTask DisposeAsync()
        {
            if (_sender != null) await _sender.DisposeAsync();
            if (_client != null) await _client.DisposeAsync();
        }
    }
}

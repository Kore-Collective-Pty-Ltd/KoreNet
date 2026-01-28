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

    /// <summary>
    /// Default escalation service implementation.
    /// In production, this should be replaced with Azure Service Bus integration.
    /// </summary>
    public class DefaultEscalationService : IEscalationService
    {
        private readonly ILogger<DefaultEscalationService> _logger;

        public DefaultEscalationService(ILogger<DefaultEscalationService> logger)
        {
            _logger = logger;
        }

        public Task NotifyBreakCreatedAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            _logger.LogWarning(
                "Break created notification: {BreakId} ({BreakType}), severity: {Severity}",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity);

            // In production, publish to Azure Service Bus
            // await _serviceBus.PublishAsync(new BreakCreatedEvent(breakEntity), cancellationToken);

            return Task.CompletedTask;
        }

        public Task NotifyEscalationAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            string fromQueue,
            string toQueue,
            string reason,
            CancellationToken cancellationToken = default)
        {
            _logger.LogWarning(
                "Break escalation notification: {BreakId} from {FromQueue} to {ToQueue}: {Reason}",
                breakEntity.BreakId,
                fromQueue,
                toQueue,
                reason);

            // In production, publish to Azure Service Bus
            // await _serviceBus.PublishAsync(new BreakEscalatedEvent(breakEntity, fromQueue, toQueue, reason), cancellationToken);

            return Task.CompletedTask;
        }

        public Task NotifySlaBreachAsync(
            Entities.ReconciliationBreakEntity breakEntity,
            CancellationToken cancellationToken = default)
        {
            _logger.LogError(
                "SLA breach notification: {BreakId} ({BreakType}), severity: {Severity}, deadline: {Deadline}",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.Severity,
                breakEntity.SlaDeadline);

            // In production, publish to Azure Service Bus and trigger pager for P0/P1
            // await _serviceBus.PublishAsync(new SlaBreachEvent(breakEntity), cancellationToken);

            return Task.CompletedTask;
        }
    }
}

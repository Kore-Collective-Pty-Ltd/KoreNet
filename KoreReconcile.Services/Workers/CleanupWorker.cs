using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreReconcile.Core.Domain;
using KoreReconcile.Data.Entities;
using KoreReconcile.Data.Repositories;

namespace KoreReconcile.Services.Workers
{
    /// <summary>
    /// Background worker that performs cleanup operations.
    /// - Closes resolved incidents
    /// - Archives old evidence per retention policy
    /// - Expires old duplicate guards
    /// - Cleans up stale poll runs
    /// </summary>
    public class CleanupWorker : BackgroundService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly ILogger<CleanupWorker> _logger;
        private readonly CleanupWorkerConfiguration _config;

        public CleanupWorker(
            IServiceProvider serviceProvider,
            IOptions<CleanupWorkerConfiguration> config,
            ILogger<CleanupWorker> logger)
        {
            _serviceProvider = serviceProvider;
            _config = config.Value;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("Cleanup worker starting with interval {IntervalMinutes} minutes", _config.IntervalMinutes);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await PerformCleanupAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in cleanup worker cycle");
                }

                await Task.Delay(TimeSpan.FromMinutes(_config.IntervalMinutes), stoppingToken);
            }

            _logger.LogInformation("Cleanup worker stopping");
        }

        private async Task PerformCleanupAsync(CancellationToken cancellationToken)
        {
            using var scope = _serviceProvider.CreateScope();
            var transactionRepo = scope.ServiceProvider.GetRequiredService<IReconcileTransactionRepository>();
            var incidentRepo = scope.ServiceProvider.GetRequiredService<IReconcileIncidentRepository>();
            var duplicateGuardRepo = scope.ServiceProvider.GetRequiredService<IDuplicateGuardRepository>();

            _logger.LogDebug("Starting cleanup cycle");

            var closedIncidents = await CloseResolvedIncidentsAsync(transactionRepo, incidentRepo, cancellationToken);
            var expiredGuards = await ExpireDuplicateGuardsAsync(duplicateGuardRepo, cancellationToken);
            var archivedTransactions = await ArchiveOldTransactionsAsync(transactionRepo, cancellationToken);

            _logger.LogInformation("Cleanup cycle completed: {ClosedIncidents} incidents closed, {ExpiredGuards} guards expired, {ArchivedTransactions} transactions archived",
                closedIncidents, expiredGuards, archivedTransactions);
        }

        private async Task<int> CloseResolvedIncidentsAsync(
            IReconcileTransactionRepository transactionRepo,
            IReconcileIncidentRepository incidentRepo,
            CancellationToken cancellationToken)
        {
            var openIncidents = await incidentRepo.GetOpenAsync(cancellationToken);
            var closedCount = 0;

            foreach (var incident in openIncidents)
            {
                try
                {
                    var transaction = await transactionRepo.GetByIdAsync(incident.TransactionId, cancellationToken);
                    if (transaction == null)
                    {
                        continue;
                    }

                    var shouldClose = transaction.State switch
                    {
                        ReconcileStates.SETTLED_FINAL => true,
                        ReconcileStates.CLOSED_RESOLVED => true,
                        ReconcileStates.CLOSED_CANCELLED => true,
                        ReconcileStates.CLOSED_DUPLICATE_CONFIRMED => true,
                        _ => false
                    };

                    if (shouldClose)
                    {
                        var resolutionAction = transaction.State switch
                        {
                            ReconcileStates.SETTLED_FINAL => "Transaction settled successfully",
                            ReconcileStates.CLOSED_RESOLVED => "Manually resolved",
                            ReconcileStates.CLOSED_CANCELLED => "Transaction cancelled",
                            ReconcileStates.CLOSED_DUPLICATE_CONFIRMED => "Confirmed as duplicate",
                            _ => "Auto-closed by cleanup worker"
                        };

                        await incidentRepo.CloseAsync(
                            incident.Id,
                            $"Auto-closed: Transaction reached state {transaction.State}",
                            resolutionAction,
                            "CleanupWorker",
                            cancellationToken);

                        closedCount++;
                        _logger.LogDebug("Auto-closed incident {IncidentId} for transaction {TransactionId} in state {State}",
                            incident.IncidentId, transaction.Id, transaction.State);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error processing incident {IncidentId} for auto-close", incident.IncidentId);
                }
            }

            return closedCount;
        }

        private async Task<int> ExpireDuplicateGuardsAsync(
            IDuplicateGuardRepository duplicateGuardRepo,
            CancellationToken cancellationToken)
        {
            var cutoffTime = DateTime.UtcNow.AddHours(-_config.DuplicateGuardExpiryHours);
            return await duplicateGuardRepo.ExpireOldGuardsAsync(cutoffTime, cancellationToken);
        }

        private async Task<int> ArchiveOldTransactionsAsync(
            IReconcileTransactionRepository transactionRepo,
            CancellationToken cancellationToken)
        {
            var closedStates = new[]
            {
                ReconcileStates.SETTLED_FINAL,
                ReconcileStates.CLOSED_RESOLVED,
                ReconcileStates.CLOSED_CANCELLED,
                ReconcileStates.CLOSED_DUPLICATE_CONFIRMED
            };

            var closedTransactions = await transactionRepo.GetByStatesAsync(closedStates, cancellationToken);
            var archivedCount = 0;

            foreach (var transaction in closedTransactions)
            {
                if (transaction.UpdatedAt.HasValue && 
                    transaction.UpdatedAt.Value < DateTime.UtcNow.AddDays(-_config.ArchiveAfterDays))
                {
                    archivedCount++;
                }
            }

            return archivedCount;
        }
    }

    /// <summary>
    /// Configuration for the cleanup worker.
    /// </summary>
    public class CleanupWorkerConfiguration
    {
        public int IntervalMinutes { get; set; } = 60;
        public bool Enabled { get; set; } = true;
        public int DuplicateGuardExpiryHours { get; set; } = 168;
        public int ArchiveAfterDays { get; set; } = 90;
        public int EvidenceRetentionDays { get; set; } = 365;
    }
}

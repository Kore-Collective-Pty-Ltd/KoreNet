using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using OmniView.Ingestion.Services;
using OmniView.Reporting.Services;

namespace OmniView.Service.Workers
{
    public class OmniViewVisibilityWorker : BackgroundService
    {
        private readonly ILogger<OmniViewVisibilityWorker> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly OmniViewConfiguration _config;
        private readonly TimeSpan _pollingInterval = TimeSpan.FromMinutes(5);

        public OmniViewVisibilityWorker(
            ILogger<OmniViewVisibilityWorker> logger,
            IServiceScopeFactory scopeFactory,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _scopeFactory = scopeFactory;
            _config = config.Value;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("OmniView Visibility Worker starting");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessVisibilityEnforcementCycleAsync(stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in visibility enforcement cycle");
                }

                await Task.Delay(_pollingInterval, stoppingToken);
            }

            _logger.LogInformation("OmniView Visibility Worker stopping");
        }

        private async Task ProcessVisibilityEnforcementCycleAsync(CancellationToken ct)
        {
            using var scope = _scopeFactory.CreateScope();

            var ingestionOrchestrator = scope.ServiceProvider.GetRequiredService<IngestionOrchestrator>();
            var mergeEngine = scope.ServiceProvider.GetRequiredService<ILedgerMergeEngine>();
            var visibilityEnforcer = scope.ServiceProvider.GetRequiredService<ILickVisibilityEnforcer>();
            var uvEngine = scope.ServiceProvider.GetRequiredService<IUvEngine>();

            var dateFrom = DateTime.UtcNow.AddHours(-1);
            var dateTo = DateTime.UtcNow;

            _logger.LogInformation(
                "Starting visibility enforcement cycle. DateFrom: {DateFrom}, DateTo: {DateTo}",
                dateFrom, dateTo);

            var ingestionResult = await ingestionOrchestrator.IngestAllSourcesAsync(dateFrom, dateTo, null, ct);

            if (ingestionResult.Transactions.Count == 0)
            {
                _logger.LogInformation("No new transactions to process");
                return;
            }

            _logger.LogInformation("Ingested {Count} transactions", ingestionResult.Transactions.Count);

            var mergeResult = await mergeEngine.MergeTransactionsAsync(ingestionResult.Transactions, ct);
            _logger.LogInformation("Merged into {Count} unique transactions", mergeResult.MergedTransactions.Count);

            var transactionsToEnforce = mergeResult.MergedTransactions
                .Where(t => t.Status == TransactionStatus.Completed || t.Status == TransactionStatus.Settled)
                .Where(t => t.VisibilityState < VisibilityState.Spendable)
                .ToList();

            _logger.LogInformation("Found {Count} transactions requiring visibility enforcement", transactionsToEnforce.Count);

            foreach (var tx in transactionsToEnforce)
            {
                var targetState = DetermineTargetVisibilityState(tx);
                var level = DetermineLickLevel(tx);

                var result = await visibilityEnforcer.EnforceVisibilityAsync(tx, targetState, level, ct);

                if (result.Success)
                {
                    _logger.LogInformation(
                        "Enforced visibility for {TransactionId}: {OldState} -> {NewState}",
                        tx.TransactionId, result.PreviousState, result.NewState);

                    if (tx.VisibilityState >= VisibilityState.Available)
                    {
                        await visibilityEnforcer.AnchorTransactionAsync(tx, AnchorType.UllOnly, ct);
                    }

                    await uvEngine.BroadcastTransactionAsync(tx, null, ct);
                }
                else
                {
                    _logger.LogWarning(
                        "Failed to enforce visibility for {TransactionId}: {Error}",
                        tx.TransactionId, result.ErrorMessage);
                }
            }

            _logger.LogInformation("Visibility enforcement cycle completed");
        }

        private VisibilityState DetermineTargetVisibilityState(TransactionUnified tx)
        {
            if (tx.Status == TransactionStatus.Settled)
            {
                return VisibilityState.Spendable;
            }

            if (tx.Status == TransactionStatus.Completed)
            {
                return tx.Direction == TransactionDirection.Inbound
                    ? VisibilityState.Available
                    : VisibilityState.Dependable;
            }

            return VisibilityState.Visible;
        }

        private LickLevel DetermineLickLevel(TransactionUnified tx)
        {
            if (tx.Amount >= 150_000_000)
            {
                return LickLevel.Sovereign;
            }

            if (tx.SourceSystems.Count > 3 || tx.SourceConflicts.Count > 0)
            {
                return LickLevel.Universal;
            }

            return LickLevel.Standard;
        }
    }
}

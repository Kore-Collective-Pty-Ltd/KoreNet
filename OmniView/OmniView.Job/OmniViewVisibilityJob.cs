using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using OmniView.Ingestion.Services;
using OmniView.Reporting.Services;

namespace OmniView.Job
{
    public class OmniViewVisibilityJob : IOmniViewVisibilityJob
    {
        private readonly ILogger<OmniViewVisibilityJob> _logger;
        private readonly OmniViewConfiguration _config;
        private readonly IngestionOrchestrator _ingestionOrchestrator;
        private readonly ILedgerMergeEngine _mergeEngine;
        private readonly ILickVisibilityEnforcer _visibilityEnforcer;
        private readonly IUvEngine _uvEngine;
        private readonly ReportGenerator _reportGenerator;

        private JobStatus _status = new();
        private CancellationTokenSource? _cts;

        public OmniViewVisibilityJob(
            ILogger<OmniViewVisibilityJob> logger,
            IOptions<OmniViewConfiguration> config,
            IngestionOrchestrator ingestionOrchestrator,
            ILedgerMergeEngine mergeEngine,
            ILickVisibilityEnforcer visibilityEnforcer,
            IUvEngine uvEngine,
            ReportGenerator reportGenerator)
        {
            _logger = logger;
            _config = config.Value;
            _ingestionOrchestrator = ingestionOrchestrator;
            _mergeEngine = mergeEngine;
            _visibilityEnforcer = visibilityEnforcer;
            _uvEngine = uvEngine;
            _reportGenerator = reportGenerator;
        }

                        public async Task<OmniViewReport> ExecuteAsync(
                    DateTime dateFrom,
                    DateTime dateTo,
                    List<string>? accountFilter = null,
                    CancellationToken ct = default)
                {
                    _cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
                    var startedAt = DateTime.UtcNow;

                    _status = new JobStatus
                    {
                        JobId = jobId,
                        State = JobState.Running,
                        StartedAt = startedAt
                    };

                    var report = new OmniViewReport
                    {
                        ReportId = jobId,
                        GeneratedAt = startedAt,
                        DateFrom = dateFrom,
                        DateTo = dateTo
                    };

                    try
                    {
                        _logger.LogInformation(
                            "Starting OmniView Visibility Job {JobId}. DateFrom: {DateFrom}, DateTo: {DateTo}",
                            jobId, dateFrom, dateTo);

                        UpdateStatus("Ingestion", "Ingesting transactions from all sources");
                        var ingestionResult = await _ingestionOrchestrator.IngestAllSourcesAsync(
                            dateFrom, dateTo, accountFilter, _cts.Token);

                        if (!ingestionResult.Success && ingestionResult.Transactions.Count == 0)
                        {
                            _logger.LogError("Ingestion failed with no transactions");
                            _status.State = JobState.Failed;
                            _status.ErrorMessage = "Ingestion failed with no transactions";
                            return report;
                        }

                        _logger.LogInformation("Ingested {Count} transactions from {Sources} sources",
                            ingestionResult.TotalTransactionsIngested,
                            ingestionResult.SourceResults.Count(r => r.Success));

                        UpdateStatus("Merge", "Merging and deduplicating transactions");
                        var mergeResult = await _mergeEngine.MergeTransactionsAsync(
                            ingestionResult.Transactions, _cts.Token);

                        if (!mergeResult.Success)
                        {
                            _logger.LogWarning("Merge completed with issues: {Issues}",
                                string.Join(", ", mergeResult.AuditTrail));
                        }

                        _logger.LogInformation(
                            "Merged {Input} transactions into {Output} unique transactions. Duplicates: {Dups}, Conflicts: {Conflicts}",
                            ingestionResult.TotalTransactionsIngested,
                            mergeResult.MergedTransactions.Count,
                            mergeResult.DuplicatesFound,
                            mergeResult.ConflictsDetected);

                        UpdateStatus("Visibility", "Enforcing visibility states");
                        var visibilityResults = await EnforceVisibilityForAllAsync(
                            mergeResult.MergedTransactions, _cts.Token);

                        _logger.LogInformation("Enforced visibility for {Count} transactions",
                            visibilityResults.Count(r => r.Success));

                        UpdateStatus("Anchoring", "Anchoring transactions to ULL and blockchain");
                        var anchorResults = await AnchorAllTransactionsAsync(
                            mergeResult.MergedTransactions, _cts.Token);

                        _logger.LogInformation("Created {Count} anchors", anchorResults.Count(r => r.Success));

                        UpdateStatus("Broadcasting", "Broadcasting to UV Engine");
                        var broadcastResults = await _uvEngine.BroadcastBatchAsync(
                            mergeResult.MergedTransactions, null, _cts.Token);

                        _logger.LogInformation("Broadcasted {Count} transactions to UV Engine",
                            broadcastResults.Count(r => r.Success));

                        UpdateStatus("Reporting", "Generating reports");
                        var reportGenResult = await GenerateReportsAsync(
                            mergeResult.MergedTransactions,
                            visibilityResults,
                            anchorResults,
                            dateFrom,
                            dateTo,
                            _cts.Token);

                        _logger.LogInformation("Generated {Count} reports", reportGenResult.ReportsGenerated);

                        report = CreateMasterReport(
                            mergeResult.MergedTransactions,
                            visibilityResults,
                            anchorResults,
                            dateFrom,
                            dateTo);

                        _status.State = JobState.Completed;
                        _status.CompletedAt = DateTime.UtcNow;
                        _status.Progress = 100;

                        _logger.LogInformation(
                            "Job {JobId} completed successfully in {Duration}ms",
                            jobId, (DateTime.UtcNow - startedAt).TotalMilliseconds);
                    }
                    catch (OperationCanceledException)
                    {
                        _status.State = JobState.Cancelled;
                        _logger.LogWarning("Job {JobId} was cancelled", jobId);
                    }
                    catch (Exception ex)
                    {
                        _status.State = JobState.Failed;
                        _status.ErrorMessage = ex.Message;
                        _logger.LogError(ex, "Job {JobId} failed", jobId);
                    }

                    return report;
                }

                public Task<JobStatus> GetStatusAsync(string jobRunId, CancellationToken ct = default)
                {
                    return Task.FromResult(_status); // Production: sync result wrapped
                }

                public Task<bool> CancelAsync(string jobRunId, CancellationToken ct = default)
                {
                    _cts?.Cancel();
                    _status.State = JobState.Cancelling;
                    return Task.FromResult(true); // Production: sync result wrapped
                }

        private async Task<List<VisibilityEnforcementResult>> EnforceVisibilityForAllAsync(
            List<TransactionUnified> transactions,
            CancellationToken ct)
        {
            var results = new List<VisibilityEnforcementResult>();

            var completedTransactions = transactions
                .Where(t => t.Status == TransactionStatus.Completed || t.Status == TransactionStatus.Settled)
                .ToList();

            _logger.LogInformation(
                "Enforcing visibility for {Count} completed/settled transactions",
                completedTransactions.Count);

            foreach (var tx in completedTransactions)
            {
                var targetState = DetermineTargetVisibilityState(tx);

                if (tx.VisibilityState < targetState)
                {
                    var level = DetermineLickLevel(tx);
                    var result = await _visibilityEnforcer.EnforceVisibilityAsync(
                        tx, targetState, level, ct);
                    results.Add(result);
                }
            }

            return results;
        }

        private async Task<List<AnchorResult>> AnchorAllTransactionsAsync(
            List<TransactionUnified> transactions,
            CancellationToken ct)
        {
            var results = new List<AnchorResult>();

            var transactionsToAnchor = transactions
                .Where(t => t.VisibilityState >= VisibilityState.Available && string.IsNullOrEmpty(t.AnchorHash))
                .ToList();

            _logger.LogInformation(
                "Anchoring {Count} transactions",
                transactionsToAnchor.Count);

            foreach (var tx in transactionsToAnchor)
            {
                var anchorType = DetermineAnchorType(tx);
                var result = await _visibilityEnforcer.AnchorTransactionAsync(tx, anchorType, ct);
                results.Add(result);
            }

            return results;
        }

        private async Task<ReportGenerationResult> GenerateReportsAsync(
            List<TransactionUnified> transactions,
            List<VisibilityEnforcementResult> visibilityResults,
            List<AnchorResult> anchorResults,
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct)
        {
            var result = new ReportGenerationResult();

            try
            {
                var accountGroups = transactions
                    .GroupBy(t => t.SenderAccountId ?? t.ReceiverAccountId ?? t.VaultId ?? "UNKNOWN")
                    .Where(g => !string.IsNullOrEmpty(g.Key) && g.Key != "UNKNOWN")
                    .ToList();

                _logger.LogInformation("Generating reports for {Count} accounts", accountGroups.Count);

                foreach (var group in accountGroups)
                {
                    var accountReport = CreateAccountReport(
                        group.Key,
                        group.ToList(),
                        visibilityResults.Where(r => group.Any(t => t.TransactionId == r.TransactionId)).ToList(),
                        anchorResults.Where(r => group.Any(t => t.TransactionId == r.TransactionId)).ToList());

                    var pdfPath = await _reportGenerator.GenerateAccountReportPdfAsync(
                        accountReport, _config.Output.ReportOutputDir, ct);

                    if (!string.IsNullOrEmpty(pdfPath))
                    {
                        result.ReportPaths.Add(pdfPath);
                        result.ReportsGenerated++;
                    }
                }

                var masterReport = CreateMasterReport(
                    transactions,
                    visibilityResults,
                    anchorResults,
                    dateFrom,
                    dateTo);

                var masterPdfPath = await _reportGenerator.GenerateMasterReportPdfAsync(
                    masterReport, _config.Output.ReportOutputDir, ct);

                if (!string.IsNullOrEmpty(masterPdfPath))
                {
                    result.ReportPaths.Add(masterPdfPath);
                    result.ReportsGenerated++;
                    result.MasterReportPath = masterPdfPath;
                }

                var csvPath = await _reportGenerator.ExportToCsvAsync(
                    transactions, _config.Output.ExportOutputDir, ct);
                if (!string.IsNullOrEmpty(csvPath))
                {
                    result.ExportPaths.Add(csvPath);
                }

                var jsonPath = await _reportGenerator.ExportToJsonAsync(
                    transactions, _config.Output.ExportOutputDir, ct);
                if (!string.IsNullOrEmpty(jsonPath))
                {
                    result.ExportPaths.Add(jsonPath);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate reports");
            }

            return result;
        }

        private VisibilityState DetermineTargetVisibilityState(TransactionUnified tx)
        {
            if (tx.Status == TransactionStatus.Settled)
            {
                return VisibilityState.Spendable;
            }

            if (tx.Status == TransactionStatus.Completed)
            {
                if (tx.Direction == TransactionDirection.Inbound)
                {
                    return VisibilityState.Available;
                }
                return VisibilityState.Dependable;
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

        private AnchorType DetermineAnchorType(TransactionUnified tx)
        {
            if (tx.Amount >= 10_000_000)
            {
                return AnchorType.UllAndBlockchain;
            }

            if (!string.IsNullOrEmpty(tx.BlockchainTxHash))
            {
                return AnchorType.BlockchainOnly;
            }

            return AnchorType.UllOnly;
        }

        private AccountReport CreateAccountReport(
            string accountId,
            List<TransactionUnified> transactions,
            List<VisibilityEnforcementResult> visibilityResults,
            List<AnchorResult> anchorResults)
        {
            var report = new AccountReport
            {
                AccountId = accountId,
                ReportGeneratedAt = DateTime.UtcNow,
                TotalTransactions = transactions.Count
            };

            foreach (var tx in transactions)
            {
                report.Transactions.Add(tx);

                switch (tx.VisibilityState)
                {
                    case VisibilityState.Visible:
                        report.VisibleBalance += tx.Direction == TransactionDirection.Inbound ? tx.Amount : -tx.Amount;
                        break;
                    case VisibilityState.Dependable:
                        report.DependableBalance += tx.Direction == TransactionDirection.Inbound ? tx.Amount : -tx.Amount;
                        break;
                    case VisibilityState.Available:
                        report.AvailableBalance += tx.Direction == TransactionDirection.Inbound ? tx.Amount : -tx.Amount;
                        break;
                    case VisibilityState.Spendable:
                        report.SpendableBalance += tx.Direction == TransactionDirection.Inbound ? tx.Amount : -tx.Amount;
                        break;
                }
            }

            report.EnforcementResults.AddRange(visibilityResults);

            return report;
        }

        private OmniViewReport CreateMasterReport(
            List<TransactionUnified> transactions,
            List<VisibilityEnforcementResult> visibilityResults,
            List<AnchorResult> anchorResults,
            DateTime dateFrom,
            DateTime dateTo)
        {
            var report = new OmniViewReport
            {
                ReportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                GeneratedAt = DateTime.UtcNow,
                DateFrom = dateFrom,
                DateTo = dateTo
            };

            report.Summary = new OmniViewSummary
            {
                TotalTransactions = transactions.Count,
                VisibleTransactions = transactions.Count(t => t.VisibilityState >= VisibilityState.Visible),
                DependableTransactions = transactions.Count(t => t.VisibilityState >= VisibilityState.Dependable),
                AvailableTransactions = transactions.Count(t => t.VisibilityState >= VisibilityState.Available),
                SpendableTransactions = transactions.Count(t => t.VisibilityState >= VisibilityState.Spendable),
                TotalInboundAmount = transactions.Where(t => t.Direction == TransactionDirection.Inbound).Sum(t => t.Amount),
                TotalOutboundAmount = transactions.Where(t => t.Direction == TransactionDirection.Outbound).Sum(t => t.Amount),
                UniqueAccounts = transactions
                    .SelectMany(t => new[] { t.SenderAccountId, t.ReceiverAccountId, t.VaultId })
                    .Where(a => !string.IsNullOrEmpty(a))
                    .Distinct()
                    .Count(),
                DataSourcesUsed = transactions.SelectMany(t => t.SourceSystems).Distinct().Count()
            };

            report.Transactions.AddRange(transactions);

            foreach (var vr in visibilityResults)
            {
                report.EnforcementResults.Add(vr);
            }

            foreach (var ar in anchorResults.Where(a => a.Success))
            {
                report.Anchors.Add(new AnchorRecord
                {
                    TransactionId = ar.TransactionId,
                    AnchorHash = ar.AnchorHash ?? string.Empty,
                    AnchorType = ar.AnchorType.ToString(),
                    UllAnchored = ar.UllAnchored,
                    UllRid = ar.UllRid,
                    BlockchainAnchored = ar.BlockchainAnchored,
                    BlockchainNetwork = ar.BlockchainNetwork,
                    BlockchainTxHash = ar.BlockchainTxHash,
                    AnchoredAt = ar.AnchoredAt
                });
            }

            return report;
        }

        private void UpdateStatus(string step, string message)
        {
            _status.CurrentStep = step;
            _status.StatusMessage = message;
            _logger.LogInformation("[{Step}] {Message}", step, message);
        }
    }

    public class JobResult
    {
        public string JobId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TransactionsIngested { get; set; }
        public int TransactionsProcessed { get; set; }
        public int DuplicatesRemoved { get; set; }
        public int ConflictsResolved { get; set; }
        public int VisibilityEnforcements { get; set; }
        public int AnchorsCreated { get; set; }
        public int UvBroadcasts { get; set; }
        public int ReportsGenerated { get; set; }
        public List<string> ReportPaths { get; set; } = new();
    }

    public class ReportGenerationResult
    {
        public int ReportsGenerated { get; set; }
        public List<string> ReportPaths { get; set; } = new();
        public List<string> ExportPaths { get; set; } = new();
        public string? MasterReportPath { get; set; }
    }
}

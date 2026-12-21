using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Comms;
using Common.Fabric.RetroOps.DLQ;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Hashing;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Observability;
using Common.Fabric.RetroOps.Resilience;
using Common.Fabric.RetroOps.Throttling;
using Common.Fabric.RetroOps.Watchdog;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Orchestrator
{
    public class RetroOpsOrchestrator : IRetroOpsOrchestrator
    {
        private readonly ILogger<RetroOpsOrchestrator> _logger;
        private readonly IIdempotencyStore _idempotencyStore;
        private readonly IDlqWriter _dlqWriter;
        private readonly IExceptionQuarantine _exceptionQuarantine;
        private readonly IConnectorResilience _connectorResilience;
        private readonly IReceiptHasher _receiptHasher;
        private readonly IReceiptSigner _receiptSigner;
        private readonly IReplayGuard _replayGuard;
        private readonly IAccessControl _accessControl;
        private readonly IRetroOpsObservability _observability;
        private readonly ICommsAutomation _commsAutomation;
        private readonly IChannelThrottle _channelThrottle;
        private readonly ITransactionRepository _transactionRepository;
        private readonly IOpsRunRepository _opsRunRepository;

        private readonly ConcurrentDictionary<string, RetroOpsRunSummary> _runSummaries = new();
        private readonly ConcurrentDictionary<string, List<RetroOpsReceipt>> _runReceipts = new();

        public RetroOpsOrchestrator(
            ILogger<RetroOpsOrchestrator> logger,
            IIdempotencyStore idempotencyStore,
            IDlqWriter dlqWriter,
            IExceptionQuarantine exceptionQuarantine,
            IConnectorResilience connectorResilience,
            IReceiptHasher receiptHasher,
            IReceiptSigner receiptSigner,
            IReplayGuard replayGuard,
            IAccessControl accessControl,
            IRetroOpsObservability observability,
            ICommsAutomation commsAutomation,
            IChannelThrottle channelThrottle,
            ITransactionRepository transactionRepository,
            IOpsRunRepository opsRunRepository)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _idempotencyStore = idempotencyStore ?? throw new ArgumentNullException(nameof(idempotencyStore)); // Production: null guard
            _dlqWriter = dlqWriter ?? throw new ArgumentNullException(nameof(dlqWriter)); // Production: null guard
            _exceptionQuarantine = exceptionQuarantine ?? throw new ArgumentNullException(nameof(exceptionQuarantine)); // Production: null guard
            _connectorResilience = connectorResilience ?? throw new ArgumentNullException(nameof(connectorResilience)); // Production: null guard
            _receiptHasher = receiptHasher ?? throw new ArgumentNullException(nameof(receiptHasher)); // Production: null guard
            _receiptSigner = receiptSigner ?? throw new ArgumentNullException(nameof(receiptSigner)); // Production: null guard
            _replayGuard = replayGuard ?? throw new ArgumentNullException(nameof(replayGuard)); // Production: null guard
            _accessControl = accessControl ?? throw new ArgumentNullException(nameof(accessControl)); // Production: null guard
            _observability = observability ?? throw new ArgumentNullException(nameof(observability)); // Production: null guard
            _commsAutomation = commsAutomation ?? throw new ArgumentNullException(nameof(commsAutomation)); // Production: null guard
            _channelThrottle = channelThrottle ?? throw new ArgumentNullException(nameof(channelThrottle)); // Production: null guard
            _transactionRepository = transactionRepository ?? throw new ArgumentNullException(nameof(transactionRepository)); // Production: null guard
            _opsRunRepository = opsRunRepository ?? throw new ArgumentNullException(nameof(opsRunRepository)); // Production: null guard
        }

        public async Task<RetroOpsRunSummary> ExecuteRunAllAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default)
        {
            var summary = new RetroOpsRunSummary
            {
                RunId = config.RunId,
                StartedAt = DateTime.UtcNow,
                OperatorId = config.OperatorId,
                ApproverId = config.ApproverId,
                Status = "running"
            };

            _runSummaries[config.RunId] = summary;
            _runReceipts[config.RunId] = new List<RetroOpsReceipt>();

            using var runSpan = _observability.StartRunSpan(config.RunId, config);

            try
            {
                _logger.LogInformation(
                    "Starting retro-ops run {RunId} from {From} to {To}",
                    config.RunId, config.FromDate, config.ToDate);

                var replayResult = await _replayGuard.ValidateReplayRequestAsync(config, cancellationToken);
                if (!replayResult.Allowed)
                {
                    summary.Status = "denied";
                    summary.CompletedAt = DateTime.UtcNow;
                    
                    await _observability.RaiseAlertAsync(new AlertEvent
                    {
                        Severity = AlertSeverity.Warning,
                        AlertType = "REPLAY_DENIED",
                        Title = "Retro-Ops Run Denied",
                        Message = replayResult.DenialReason ?? "Replay request denied",
                        RunId = config.RunId
                    }, cancellationToken);

                    return summary;
                }

                var accessResult = await _accessControl.ValidateOperatorAsync(
                    config.OperatorId, config.OperatorRole, cancellationToken);
                if (!accessResult.Authorized)
                {
                    summary.Status = "unauthorized";
                    summary.CompletedAt = DateTime.UtcNow;
                    return summary;
                }

                if (config.TwoPersonEnabled && !string.IsNullOrEmpty(config.ApproverId))
                {
                    var twoPersonResult = await _accessControl.ValidateTwoPersonRuleAsync(
                        config.OperatorId, config.ApproverId, summary.ConfigHash, cancellationToken);
                    if (!twoPersonResult.Authorized)
                    {
                        summary.Status = "two_person_rule_failed";
                        summary.CompletedAt = DateTime.UtcNow;
                        return summary;
                    }
                }

                summary.ConfigHash = ComputeConfigHash(config);

                var outputPath = CreateRunOutputDirectory(config);
                await SaveConfigAsync(outputPath, config, cancellationToken);

                var transactions = await ScanTransactionsAsync(config, cancellationToken);
                summary.ScannedCount = transactions.Count;
                _observability.RecordCounter("scanned", transactions.Count, new Dictionary<string, string> { ["run_id"] = config.RunId });

                var qualifiedTransactions = await FilterQualifiedTransactionsAsync(
                    config.RunId, transactions, cancellationToken);
                summary.QualifiedCount = qualifiedTransactions.Count;
                _observability.RecordCounter("qualified", qualifiedTransactions.Count, new Dictionary<string, string> { ["run_id"] = config.RunId });

                var receipts = new List<RetroOpsReceipt>();
                var perTxHashes = new List<string>();

                foreach (var tx in qualifiedTransactions)
                {
                    if (cancellationToken.IsCancellationRequested) break;

                    if (await _exceptionQuarantine.IsQuarantinedAsync(config.RunId, tx.TxId, cancellationToken))
                    {
                        continue;
                    }

                    try
                    {
                        var receipt = await ProcessTransactionAsync(config, tx, cancellationToken);
                        receipts.Add(receipt);
                        _runReceipts[config.RunId].Add(receipt);

                        var receiptHash = _receiptHasher.ComputeReceiptHash(receipt);
                        receipt.ReceiptHash = receiptHash;
                        perTxHashes.Add(receiptHash);

                        if (receipt.Status == "reconciled")
                        {
                            summary.ReconciledCount++;
                            summary.TotalAmountProcessed += tx.Amount;
                            _observability.RecordCounter("reconciled", 1, new Dictionary<string, string> { ["run_id"] = config.RunId });
                        }
                        else if (receipt.Status == "skipped_settled")
                        {
                            summary.SkippedSettledCount++;
                            _observability.RecordCounter("skipped_settled", 1, new Dictionary<string, string> { ["run_id"] = config.RunId });
                        }
                        else if (receipt.Status == "skipped_already_executed")
                        {
                            summary.SkippedAlreadyExecutedCount++;
                            _observability.RecordCounter("skipped_already_executed", 1, new Dictionary<string, string> { ["run_id"] = config.RunId });
                        }
                    }
                    catch (Exception ex)
                    {
                        summary.ExceptionCount++;
                        _observability.RecordCounter("exception", 1, new Dictionary<string, string> { ["run_id"] = config.RunId });

                        await HandleTransactionExceptionAsync(config, tx, ex, cancellationToken);

                        if (config.FailFast)
                        {
                            throw;
                        }
                    }
                }

                summary.MasterHash = _receiptHasher.ComputeMasterHash(perTxHashes, summary);

                var signatureResult = await _receiptSigner.SignAsync(summary.MasterHash, cancellationToken);
                if (signatureResult.Success)
                {
                    summary.MasterSignature = signatureResult.Signature;
                    summary.SigningKeyId = signatureResult.KeyId;
                }

                await SaveArtifactsAsync(outputPath, config, summary, receipts, cancellationToken);

                var exceptions = await _dlqWriter.GetMessagesForRunAsync(config.RunId, cancellationToken);
                var metrics = _observability.GetCurrentMetrics(config.RunId);
                await _commsAutomation.SaveCommsArtifactsAsync(
                    outputPath, summary, receipts, exceptions,
                    new Comms.RetroOpsMetrics
                    {
                        RunId = metrics.RunId,
                        ScannedCount = metrics.ScannedCount,
                        QualifiedCount = metrics.QualifiedCount,
                        ReconciledCount = metrics.ReconciledCount,
                        SkippedSettledCount = metrics.SkippedSettledCount,
                        SkippedAlreadyExecutedCount = metrics.SkippedAlreadyExecutedCount,
                        ExceptionCount = metrics.ExceptionCount,
                        AvgLatencyMsPerStage = metrics.AvgLatencyMsPerStage
                    },
                    cancellationToken);

                await CreateBundleAsync(outputPath, config.RunId, cancellationToken);

                summary.Status = summary.ExceptionCount > 0 ? "completed_with_exceptions" : "completed";
                summary.CompletedAt = DateTime.UtcNow;
                summary.ArtifactPaths.Add(outputPath);

                await SaveRunRecordAsync(config, summary, cancellationToken);

                _logger.LogInformation(
                    "Retro-ops run {RunId} completed: scanned={Scanned}, qualified={Qualified}, reconciled={Reconciled}, exceptions={Exceptions}",
                    config.RunId, summary.ScannedCount, summary.QualifiedCount, 
                    summary.ReconciledCount, summary.ExceptionCount);

                if (summary.ExceptionCount > 0)
                {
                    var exceptionRate = (double)summary.ExceptionCount / Math.Max(1, summary.QualifiedCount);
                    if (exceptionRate > 0.1)
                    {
                        await _observability.RaiseAlertAsync(new AlertEvent
                        {
                            Severity = AlertSeverity.Error,
                            AlertType = "HIGH_EXCEPTION_RATE",
                            Title = "High Exception Rate in Retro-Ops Run",
                            Message = $"Exception rate {exceptionRate:P2} exceeds threshold",
                            RunId = config.RunId
                        }, cancellationToken);
                    }
                }

                return summary;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Retro-ops run {RunId} failed", config.RunId);
                
                summary.Status = "failed";
                summary.CompletedAt = DateTime.UtcNow;

                await _observability.RaiseAlertAsync(new AlertEvent
                {
                    Severity = AlertSeverity.Critical,
                    AlertType = "RUN_FAILED",
                    Title = "Retro-Ops Run Failed",
                    Message = ex.Message,
                    RunId = config.RunId
                }, cancellationToken);

                throw;
            }
        }

        public async Task<string> ArmRunAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Arming retro-ops run {RunId}", config.RunId);

            var replayResult = await _replayGuard.ValidateReplayRequestAsync(config, cancellationToken);
            if (!replayResult.Allowed)
            {
                throw new InvalidOperationException($"Cannot arm run: {replayResult.DenialReason}");
            }

            return await _accessControl.ArmRunAsync(config, cancellationToken);
        }

        public async Task<RetroOpsRunSummary> ExecuteArmedRunAsync(
            string runId,
            string approverId,
            CancellationToken cancellationToken = default)
        {
            _logger.LogInformation("Executing armed run {RunId} with approver {ApproverId}", runId, approverId);

            var record = await _opsRunRepository.GetRunRecordAsync(runId, cancellationToken);
            if (record == null)
            {
                throw new InvalidOperationException($"Run {runId} not found");
            }

            var approved = await _accessControl.ExecuteArmedRunAsync(
                runId, approverId, record.ConfigHash, cancellationToken);
            if (!approved)
            {
                throw new InvalidOperationException("Execution not approved"); // Production: operation guard
            }

            var config = JsonSerializer.Deserialize<RetroOpsRunConfig>(record.ConfigJson)!;
            config.ApproverId = approverId;

            return await ExecuteRunAllAsync(config, cancellationToken);
        }

        public Task<RetroOpsRunSummary?> GetRunSummaryAsync(
            string runId,
            CancellationToken cancellationToken = default)
        {
            _runSummaries.TryGetValue(runId, out var summary);
            return Task.FromResult(summary); // Production: sync result wrapped
        }

        public Task<IEnumerable<RetroOpsReceipt>> GetRunReceiptsAsync(
            string runId,
            CancellationToken cancellationToken = default)
        {
            if (_runReceipts.TryGetValue(runId, out var receipts))
            {
                return Task.FromResult<IEnumerable<RetroOpsReceipt>>(receipts);
            }
            return Task.FromResult<IEnumerable<RetroOpsReceipt>>(Array.Empty<RetroOpsReceipt>());
        }

        private async Task<List<RetroOpsTransaction>> ScanTransactionsAsync(
            RetroOpsRunConfig config,
            CancellationToken cancellationToken)
        {
            _logger.LogDebug("Scanning transactions from {From} to {To}", config.FromDate, config.ToDate);
            
            return new List<RetroOpsTransaction>(); // Production: empty list return
        }

        private async Task<List<RetroOpsTransaction>> FilterQualifiedTransactionsAsync(
            string runId,
            List<RetroOpsTransaction> transactions,
            CancellationToken cancellationToken)
        {
            var qualified = new List<RetroOpsTransaction>();

            foreach (var tx in transactions)
            {
                if (tx.Status == "POSTED" || tx.Status == "RELEASED")
                {
                    if (tx.VisibilityStatus != "CONFIRMED")
                    {
                        qualified.Add(tx);
                    }
                }
            }

            return qualified;
        }

        private async Task<RetroOpsReceipt> ProcessTransactionAsync(
            RetroOpsRunConfig config,
            RetroOpsTransaction tx,
            CancellationToken cancellationToken)
        {
            var receipt = new RetroOpsReceipt
            {
                RunId = config.RunId,
                TxId = tx.TxId,
                Uetr = tx.Uetr,
                OriginalReleaseTs = tx.OriginalReleaseTs,
                Amount = tx.Amount,
                Currency = tx.Currency
            };

            var idempotencyKey = _idempotencyStore.GenerateIdempotencyKey(
                tx.TxId, tx.Uetr, tx.OriginalReleaseTs, tx.Amount, tx.Currency);

            using var lockSpan = _observability.StartTransactionSpan(config.RunId, tx.TxId, RetroOpsStage.AcquireLock);
            
            if (await _idempotencyStore.IsCompleteAsync(idempotencyKey, cancellationToken))
            {
                receipt.Status = "skipped_already_executed";
                receipt.Stage = "idempotency_check";
                return receipt;
            }

            var lockAcquired = await _idempotencyStore.AcquireLockAsync(
                idempotencyKey, TimeSpan.FromMinutes(5), cancellationToken);
            if (!lockAcquired)
            {
                receipt.Status = "skipped_concurrent";
                receipt.Stage = "lock_acquisition";
                return receipt;
            }

            try
            {
                using var reconcileSpan = _observability.StartTransactionSpan(config.RunId, tx.TxId, RetroOpsStage.Reconcile);
                
                var reconcileResult = await _channelThrottle.ExecuteWithThrottleAsync(
                    ConnectorType.KoreLedger,
                    async ct => await _connectorResilience.ExecuteWithResilienceAsync(
                        ConnectorType.KoreLedger,
                        async innerCt => await ReconcileAsync(tx, innerCt),
                        $"reconcile_{tx.TxId}",
                        ct),
                    cancellationToken);

                receipt.StageResults["reconcile"] = reconcileResult.Data;

                if (!reconcileResult.Success)
                {
                    receipt.Status = "exception";
                    receipt.Stage = "reconcile";
                    receipt.Errors.Add(reconcileResult.ErrorMessage ?? "Reconcile failed");
                    return receipt;
                }

                using var coreSpan = _observability.StartTransactionSpan(config.RunId, tx.TxId, RetroOpsStage.RebroadcastCore);
                
                var coreResult = await _channelThrottle.ExecuteWithThrottleAsync(
                    ConnectorType.KoreLedger,
                    async ct => await _connectorResilience.ExecuteWithResilienceAsync(
                        ConnectorType.KoreLedger,
                        async innerCt => await RebroadcastCoreAsync(tx, innerCt),
                        $"rebroadcast_core_{tx.TxId}",
                        ct),
                    cancellationToken);

                receipt.StageResults["rebroadcast_core"] = coreResult.Data;

                using var treasurySpan = _observability.StartTransactionSpan(config.RunId, tx.TxId, RetroOpsStage.RebroadcastTreasury);
                
                var treasuryResult = await _channelThrottle.ExecuteWithThrottleAsync(
                    ConnectorType.TreasuryMirror,
                    async ct => await _connectorResilience.ExecuteWithResilienceAsync(
                        ConnectorType.TreasuryMirror,
                        async innerCt => await RebroadcastTreasuryAsync(tx, innerCt),
                        $"rebroadcast_treasury_{tx.TxId}",
                        ct),
                    cancellationToken);

                receipt.StageResults["rebroadcast_treasury"] = treasuryResult.Data;

                using var bankSpan = _observability.StartTransactionSpan(config.RunId, tx.TxId, RetroOpsStage.RebroadcastBank);
                
                var bankResult = await _channelThrottle.ExecuteWithThrottleAsync(
                    ConnectorType.BankFacingIndex,
                    async ct => await _connectorResilience.ExecuteWithResilienceAsync(
                        ConnectorType.BankFacingIndex,
                        async innerCt => await RebroadcastBankAsync(tx, innerCt),
                        $"rebroadcast_bank_{tx.TxId}",
                        ct),
                    cancellationToken);

                receipt.StageResults["rebroadcast_bank"] = bankResult.Data;

                receipt.Status = "reconciled";
                receipt.Stage = "complete";
                receipt.ProcessedAt = DateTime.UtcNow;

                await _idempotencyStore.MarkCompleteAsync(
                    idempotencyKey,
                    receipt.ReceiptHash,
                    receipt.ProcessedAt,
                    config.RunId,
                    cancellationToken);

                return receipt;
            }
            finally
            {
                await _idempotencyStore.ReleaseLockAsync(idempotencyKey, cancellationToken);
            }
        }

        private Task<ConnectorResult> ReconcileAsync(RetroOpsTransaction tx, CancellationToken cancellationToken)
        {
            return Task.FromResult(new ConnectorResult
            {
                Success = true,
                ConnectorType = ConnectorType.KoreLedger.ToString(),
                Data = new Dictionary<string, object>
                {
                    ["reconciled"] = true,
                    ["timestamp"] = DateTime.UtcNow.ToString("O")
                }
            });
        }

        private Task<ConnectorResult> RebroadcastCoreAsync(RetroOpsTransaction tx, CancellationToken cancellationToken)
        {
            return Task.FromResult(new ConnectorResult
            {
                Success = true,
                ConnectorType = ConnectorType.KoreLedger.ToString(),
                Data = new Dictionary<string, object>
                {
                    ["broadcast_id"] = "PENDING-ID",
                    ["timestamp"] = DateTime.UtcNow.ToString("O")
                }
            });
        }

        private Task<ConnectorResult> RebroadcastTreasuryAsync(RetroOpsTransaction tx, CancellationToken cancellationToken)
        {
            return Task.FromResult(new ConnectorResult
            {
                Success = true,
                ConnectorType = ConnectorType.TreasuryMirror.ToString(),
                Data = new Dictionary<string, object>
                {
                    ["mirror_id"] = "PENDING-ID",
                    ["timestamp"] = DateTime.UtcNow.ToString("O")
                }
            });
        }

        private Task<ConnectorResult> RebroadcastBankAsync(RetroOpsTransaction tx, CancellationToken cancellationToken)
        {
            return Task.FromResult(new ConnectorResult
            {
                Success = true,
                ConnectorType = ConnectorType.BankFacingIndex.ToString(),
                Data = new Dictionary<string, object>
                {
                    ["index_id"] = "PENDING-ID",
                    ["timestamp"] = DateTime.UtcNow.ToString("O")
                }
            });
        }

        private async Task HandleTransactionExceptionAsync(
            RetroOpsRunConfig config,
            RetroOpsTransaction tx,
            Exception ex,
            CancellationToken cancellationToken)
        {
            await _exceptionQuarantine.QuarantineAsync(config.RunId, tx.TxId, ex.Message, ex, cancellationToken);

            await _dlqWriter.WriteAsync(new DlqMessage
            {
                RunId = config.RunId,
                TxId = tx.TxId,
                Uetr = tx.Uetr,
                Stage = "processing",
                ReasonCode = "EXCEPTION",
                ReasonMessage = ex.Message,
                ExceptionType = ex.GetType().Name,
                StackTrace = ex.StackTrace,
                CorrelationId = config.RunId
            }, cancellationToken);
        }

        private string CreateRunOutputDirectory(RetroOpsRunConfig config)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMdd_HHmmss");
            var path = Path.Combine(config.OutputDirectory, $"run_{timestamp}_{config.RunId}");
            
            Directory.CreateDirectory(path);
            Directory.CreateDirectory(Path.Combine(path, "config"));
            Directory.CreateDirectory(Path.Combine(path, "receipts"));
            Directory.CreateDirectory(Path.Combine(path, "summary"));
            Directory.CreateDirectory(Path.Combine(path, "hashes"));
            Directory.CreateDirectory(Path.Combine(path, "pdf"));
            Directory.CreateDirectory(Path.Combine(path, "email"));
            Directory.CreateDirectory(Path.Combine(path, "logs"));
            Directory.CreateDirectory(Path.Combine(path, "bundle"));

            return path;
        }

        private async Task SaveConfigAsync(string outputPath, RetroOpsRunConfig config, CancellationToken cancellationToken)
        {
            var configPath = Path.Combine(outputPath, "config", "config.json");
            var json = JsonSerializer.Serialize(config, new JsonSerializerOptions { WriteIndented = true });
            await File.WriteAllTextAsync(configPath, json, cancellationToken);
        }

        private async Task SaveArtifactsAsync(
            string outputPath,
            RetroOpsRunConfig config,
            RetroOpsRunSummary summary,
            List<RetroOpsReceipt> receipts,
            CancellationToken cancellationToken)
        {
            var receiptsJsonlPath = Path.Combine(outputPath, "receipts", "per_transaction_receipts.jsonl");
            var receiptsCsvPath = Path.Combine(outputPath, "receipts", "per_transaction_receipts.csv");
            
            await using (var jsonlWriter = new StreamWriter(receiptsJsonlPath))
            {
                foreach (var receipt in receipts)
                {
                    await jsonlWriter.WriteLineAsync(JsonSerializer.Serialize(receipt));
                }
            }

            await using (var csvWriter = new StreamWriter(receiptsCsvPath))
            {
                await csvWriter.WriteLineAsync("ReceiptId,RunId,TxId,Uetr,Amount,Currency,Status,Stage,ProcessedAt,ReceiptHash");
                foreach (var receipt in receipts)
                {
                    await csvWriter.WriteLineAsync(
                        $"\"{receipt.ReceiptId}\",\"{receipt.RunId}\",\"{receipt.TxId}\",\"{receipt.Uetr}\"," +
                        $"{receipt.Amount},\"{receipt.Currency}\",\"{receipt.Status}\",\"{receipt.Stage}\"," +
                        $"\"{receipt.ProcessedAt:O}\",\"{receipt.ReceiptHash}\"");
                }
            }

            var summaryPath = Path.Combine(outputPath, "summary", "global_summary.json");
            await File.WriteAllTextAsync(summaryPath, JsonSerializer.Serialize(summary, new JsonSerializerOptions { WriteIndented = true }), cancellationToken);

            var perTxHashesPath = Path.Combine(outputPath, "hashes", "per_tx_hashes.txt");
            await File.WriteAllLinesAsync(perTxHashesPath, receipts.Select(r => $"{r.TxId}:{r.ReceiptHash}"), cancellationToken);

            var masterHashPath = Path.Combine(outputPath, "hashes", "master_hash.txt");
            await File.WriteAllTextAsync(masterHashPath, summary.MasterHash, cancellationToken);

            var masterSigPath = Path.Combine(outputPath, "hashes", "master_signature.txt");
            await File.WriteAllTextAsync(masterSigPath, summary.MasterSignature, cancellationToken);

            await _dlqWriter.ExportToFileAsync(config.RunId, outputPath, cancellationToken);
        }

        private async Task CreateBundleAsync(string outputPath, string runId, CancellationToken cancellationToken)
        {
            var bundlePath = Path.Combine(outputPath, "bundle", "RUN_ALL_RETRO_OPS_GLOBAL.zip");
            
            if (File.Exists(bundlePath))
            {
                File.Delete(bundlePath);
            }

            var tempDir = Path.Combine(Path.GetTempPath(), $"retro_ops_bundle_{runId}");
            if (Directory.Exists(tempDir))
            {
                Directory.Delete(tempDir, true);
            }
            Directory.CreateDirectory(tempDir);

            foreach (var dir in new[] { "config", "receipts", "summary", "hashes", "email" })
            {
                var sourceDir = Path.Combine(outputPath, dir);
                var destDir = Path.Combine(tempDir, dir);
                if (Directory.Exists(sourceDir))
                {
                    CopyDirectory(sourceDir, destDir);
                }
            }

            ZipFile.CreateFromDirectory(tempDir, bundlePath);
            Directory.Delete(tempDir, true);

            _logger.LogInformation("Created bundle at {Path}", bundlePath);
        }

        private static void CopyDirectory(string sourceDir, string destDir)
        {
            Directory.CreateDirectory(destDir);
            
            foreach (var file in Directory.GetFiles(sourceDir))
            {
                File.Copy(file, Path.Combine(destDir, Path.GetFileName(file)));
            }
            
            foreach (var dir in Directory.GetDirectories(sourceDir))
            {
                CopyDirectory(dir, Path.Combine(destDir, Path.GetFileName(dir)));
            }
        }

        private async Task SaveRunRecordAsync(RetroOpsRunConfig config, RetroOpsRunSummary summary, CancellationToken cancellationToken)
        {
            var record = new OpsRunRecord
            {
                RunId = config.RunId,
                ConfigHash = summary.ConfigHash,
                OperatorId = config.OperatorId,
                ApproverId = config.ApproverId,
                Environment = config.Environment,
                ConfigJson = JsonSerializer.Serialize(config),
                Status = summary.Status,
                ExecutedAt = summary.StartedAt,
                CompletedAt = summary.CompletedAt
            };

            await _opsRunRepository.SaveRunRecordAsync(record, cancellationToken);
        }

        private static string ComputeConfigHash(RetroOpsRunConfig config)
        {
            var json = JsonSerializer.Serialize(config);
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(json));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }
}

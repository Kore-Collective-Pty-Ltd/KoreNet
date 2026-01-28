using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using OmniView.Ingestion.Services;
using OmniView.KrptListener.Models;
using OmniView.Reporting.Services;

namespace OmniView.KrptListener.Services
{
    public class KrptListenerService : BackgroundService
    {
        private readonly ILogger<KrptListenerService> _logger;
        private readonly OmniViewConfiguration _config;
        private readonly IServiceProvider _serviceProvider;
        private readonly ConcurrentDictionary<string, KrptSummary> _jobHistory;
        private ServiceBusClient? _serviceBusClient;
        private ServiceBusProcessor? _krptProcessor;

        private const string KRPT_TOPIC = "krpt.triggers";
        private const string KRPT_SUBSCRIPTION = "omniview-listener";

        private static readonly string[] ALLOWED_GOD_MODE_ROLES = new[]
        {
            "SentinelSupervisor",
            "SentinelAdmin",
            "SystemAdministrator",
            "ComplianceOfficer"
        };

        public KrptListenerService(
            ILogger<KrptListenerService> logger,
            IOptions<OmniViewConfiguration> config,
            IServiceProvider serviceProvider)
        {
            _logger = logger;
            _config = config.Value;
            _serviceProvider = serviceProvider;
            _jobHistory = new ConcurrentDictionary<string, KrptSummary>();
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var serviceBusConfig = _config.KoreNetSources.ServiceBus;

            if (!serviceBusConfig.Enabled || string.IsNullOrEmpty(serviceBusConfig.ConnectionString))
            {
                _logger.LogWarning("KRPT Listener is disabled or Service Bus connection string is empty");
                return;
            }

            try
            {
                _logger.LogInformation("Starting KRPT Listener for OmniView visibility sweeps");

                _serviceBusClient = new ServiceBusClient(serviceBusConfig.ConnectionString);

                _krptProcessor = _serviceBusClient.CreateProcessor(
                    KRPT_TOPIC,
                    KRPT_SUBSCRIPTION,
                    new ServiceBusProcessorOptions
                    {
                        AutoCompleteMessages = false,
                        MaxConcurrentCalls = 1,
                        PrefetchCount = 5,
                        MaxAutoLockRenewalDuration = TimeSpan.FromMinutes(30)
                    });

                _krptProcessor.ProcessMessageAsync += ProcessKrptMessageAsync;
                _krptProcessor.ProcessErrorAsync += ProcessErrorAsync;

                await _krptProcessor.StartProcessingAsync(stoppingToken);

                _logger.LogInformation("KRPT Listener started successfully. Listening on topic: {Topic}", KRPT_TOPIC);

                await Task.Delay(Timeout.Infinite, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                _logger.LogInformation("KRPT Listener shutdown requested");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in KRPT Listener");
            }
            finally
            {
                await StopProcessorAsync();
            }
        }

        private async Task ProcessKrptMessageAsync(ProcessMessageEventArgs args)
        {
            var messageBody = args.Message.Body.ToString();
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

            _logger.LogInformation("Received KRPT message. CorrelationId: {CorrelationId}", correlationId);

            try
            {
                var payload = JsonSerializer.Deserialize<KrptPayload>(messageBody, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });

                if (payload == null)
                {
                    _logger.LogWarning("Failed to deserialize KRPT payload");
                    await args.DeadLetterMessageAsync(args.Message, "InvalidPayload", "Failed to deserialize KRPT payload");
                    return;
                }

                if (payload.TriggerType != "OMNIVIEW_VISIBILITY_SWEEP")
                {
                    _logger.LogDebug("Ignoring non-OmniView KRPT trigger: {TriggerType}", payload.TriggerType);
                    await args.CompleteMessageAsync(args.Message);
                    return;
                }

                var summary = new KrptSummary
                {
                    KrptId = payload.KrptId,
                    JobRunId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Status = "RUNNING",
                    Mode = payload.Mode,
                    StartedAt = DateTime.UtcNow
                };

                _jobHistory[summary.JobRunId] = summary;

                if (payload.Mode == KrptMode.GOD_MODE)
                {
                    var authResult = await ValidateGodModeAuthorizationAsync(payload, args.CancellationToken);
                    if (!authResult.IsValid)
                    {
                        _logger.LogWarning("GOD_MODE authorization failed: {Reason}", authResult.Reason);
                        summary.Status = "REJECTED";
                        summary.Errors.Add($"GOD_MODE authorization failed: {authResult.Reason}");
                        summary.CompletedAt = DateTime.UtcNow;
                        await args.DeadLetterMessageAsync(args.Message, "UnauthorizedGodMode", authResult.Reason);
                        return;
                    }

                    _logger.LogInformation("GOD_MODE authorization validated for operator: {OperatorId}", payload.OperatorId);
                }

                await ExecuteVisibilitySweepAsync(payload, summary, args.CancellationToken);

                summary.CompletedAt = DateTime.UtcNow;
                summary.DurationMs = (long)(summary.CompletedAt.Value - summary.StartedAt).TotalMilliseconds;
                summary.Status = summary.Errors.Count > 0 ? "COMPLETED_WITH_ERRORS" : "COMPLETED";

                await PublishKrptSummaryAsync(summary, args.CancellationToken);

                await args.CompleteMessageAsync(args.Message);

                _logger.LogInformation(
                    "KRPT sweep completed. JobRunId: {JobRunId}, Mode: {Mode}, Duration: {Duration}ms, Transactions: {Transactions}",
                    summary.JobRunId, summary.Mode, summary.DurationMs, summary.TransactionsMerged);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing KRPT message");
                await args.AbandonMessageAsync(args.Message);
            }
        }

        private async Task ExecuteVisibilitySweepAsync(
            KrptPayload payload,
            KrptSummary summary,
            CancellationToken ct)
        {
            using var scope = _serviceProvider.CreateScope();

            var ingestionOrchestrator = scope.ServiceProvider.GetRequiredService<IngestionOrchestrator>();
            var mergeEngine = scope.ServiceProvider.GetRequiredService<ILedgerMergeEngine>();
            var visibilityEnforcer = scope.ServiceProvider.GetRequiredService<ILickVisibilityEnforcer>();
            var uvEngine = scope.ServiceProvider.GetRequiredService<IUvEngine>();
            var reportGenerator = scope.ServiceProvider.GetRequiredService<ReportGenerator>();

            try
            {
                _logger.LogInformation(
                    "Executing {Mode} visibility sweep. DateFrom: {DateFrom}, DateTo: {DateTo}, DryRun: {DryRun}",
                    payload.Mode, payload.Parameters.DateFrom, payload.Parameters.DateTo, payload.Parameters.DryRun);

                var ingestionResult = await ingestionOrchestrator.IngestAllSourcesAsync(
                    payload.Parameters.DateFrom,
                    payload.Parameters.DateTo,
                    payload.Parameters.AccountFilter.Count > 0 ? payload.Parameters.AccountFilter : null,
                    ct);

                summary.TransactionsIngested = ingestionResult.TotalTransactionsIngested;

                if (!ingestionResult.Success && ingestionResult.Transactions.Count == 0)
                {
                    summary.Errors.Add("Ingestion failed with no transactions");
                    return;
                }

                var mergeResult = await mergeEngine.MergeTransactionsAsync(ingestionResult.Transactions, ct);

                summary.TransactionsMerged = mergeResult.MergedTransactions.Count;
                summary.DuplicatesRemoved = mergeResult.DuplicatesFound;
                summary.ConflictsResolved = mergeResult.ConflictsDetected;

                if (!payload.Parameters.DryRun && payload.Parameters.EnforceVisibility)
                {
                    var lickLevel = ParseLickLevel(payload.Parameters.LickLevel);

                    foreach (var tx in mergeResult.MergedTransactions)
                    {
                        if (tx.Status == TransactionStatus.Completed || tx.Status == TransactionStatus.Settled)
                        {
                            var targetState = DetermineTargetVisibilityState(tx, payload.Mode);

                            if (tx.VisibilityState < targetState)
                            {
                                var enforcementResult = await visibilityEnforcer.EnforceVisibilityAsync(
                                    tx, targetState, lickLevel, ct);

                                if (enforcementResult.Success)
                                {
                                    summary.VisibilityEnforcements++;
                                }
                                else
                                {
                                    summary.Warnings.Add($"Failed to enforce visibility for {tx.TransactionId}: {enforcementResult.ErrorMessage}");
                                }
                            }
                        }
                    }

                    if (payload.Parameters.AnchorToBlockchain || payload.Mode == KrptMode.GOD_MODE)
                    {
                        foreach (var tx in mergeResult.MergedTransactions.Where(t => 
                            t.VisibilityState >= VisibilityState.Available && string.IsNullOrEmpty(t.AnchorHash)))
                        {
                            var anchorType = payload.Mode == KrptMode.GOD_MODE 
                                ? AnchorType.UllAndBlockchain 
                                : AnchorType.UllOnly;

                            var anchorResult = await visibilityEnforcer.AnchorTransactionAsync(tx, anchorType, ct);

                            if (anchorResult.Success)
                            {
                                summary.AnchorsCreated++;
                            }
                        }
                    }
                }

                if (payload.Parameters.BroadcastToUll)
                {
                    var broadcastResults = await uvEngine.BroadcastBatchAsync(
                        mergeResult.MergedTransactions, null, ct);

                    summary.UvBroadcasts = broadcastResults.Count(r => r.Success);
                }

                if (payload.Parameters.GenerateReports)
                {
                    var report = CreateOmniViewReport(mergeResult.MergedTransactions, payload, summary);

                    if (payload.Parameters.ReportFormats.Contains("PDF"))
                    {
                        var pdfPath = await reportGenerator.GenerateMasterReportPdfAsync(
                            report, _config.Output.ReportOutputDir, ct);

                        if (!string.IsNullOrEmpty(pdfPath))
                        {
                            summary.ReportPaths.Add(pdfPath);
                            summary.ReportsGenerated++;
                        }
                    }

                    if (payload.Parameters.ReportFormats.Contains("CSV"))
                    {
                        var csvPath = await reportGenerator.ExportToCsvAsync(
                            mergeResult.MergedTransactions, _config.Output.ExportOutputDir, ct);

                        if (!string.IsNullOrEmpty(csvPath))
                        {
                            summary.ReportPaths.Add(csvPath);
                            summary.ReportsGenerated++;
                        }
                    }

                    if (payload.Parameters.ReportFormats.Contains("JSON"))
                    {
                        var jsonPath = await reportGenerator.ExportToJsonAsync(
                            mergeResult.MergedTransactions, _config.Output.ExportOutputDir, ct);

                        if (!string.IsNullOrEmpty(jsonPath))
                        {
                            summary.ReportPaths.Add(jsonPath);
                            summary.ReportsGenerated++;
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing visibility sweep");
                summary.Errors.Add($"Sweep execution error: {ex.Message}");
            }
        }

        private async Task<(bool IsValid, string Reason)> ValidateGodModeAuthorizationAsync(
            KrptPayload payload,
            CancellationToken ct)
        {
            if (string.IsNullOrEmpty(payload.OperatorId))
            {
                return (false, "Operator ID is required for GOD_MODE");
            }

            if (string.IsNullOrEmpty(payload.OperatorRole))
            {
                return (false, "Operator role is required for GOD_MODE");
            }

            if (!ALLOWED_GOD_MODE_ROLES.Contains(payload.OperatorRole))
            {
                return (false, $"Role '{payload.OperatorRole}' is not authorized for GOD_MODE. Required roles: {string.Join(", ", ALLOWED_GOD_MODE_ROLES)}");
            }

            if (!payload.Metadata.TryGetValue("god_mode_authorization", out var authObj))
            {
                return (false, "GOD_MODE authorization metadata is required");
            }

            try
            {
                var authJson = JsonSerializer.Serialize(authObj);
                var auth = JsonSerializer.Deserialize<GodModeAuthorization>(authJson, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });

                if (auth == null)
                {
                    return (false, "Invalid GOD_MODE authorization format");
                }

                if (auth.Expiry < DateTime.UtcNow)
                {
                    return (false, "GOD_MODE authorization has expired");
                }

                if (string.IsNullOrEmpty(auth.LickSignature))
                {
                    return (false, "LICK signature is required for GOD_MODE");
                }

                var isValidSignature = await ValidateLickSignatureAsync(auth, payload, ct);
                if (!isValidSignature)
                {
                    return (false, "Invalid LICK signature for GOD_MODE authorization");
                }

                return (true, "Authorization validated");
            }
            catch (Exception ex)
            {
                return (false, $"Error validating GOD_MODE authorization: {ex.Message}");
            }
        }

        private async Task<bool> ValidateLickSignatureAsync(
            GodModeAuthorization auth,
            KrptPayload payload,
            CancellationToken ct)
        {
            var lickKey = _config.LickKrptUv?.LickSovereign?.ApiKey;
            if (string.IsNullOrEmpty(lickKey))
            {
                lickKey = _config.LickKrptUv?.LickUniversal?.ApiKey;
            }
            if (string.IsNullOrEmpty(lickKey))
            {
                lickKey = _config.LickKrptUv?.LickStandard?.ApiKey;
            }
            if (string.IsNullOrEmpty(lickKey))
            {
                _logger.LogWarning("LICK API key not configured, skipping signature validation");
                return await Task.FromResult(true);
            }

            var dataToSign = $"{payload.KrptId}|{auth.AuthorizedBy}|{auth.AuthorizationTimestamp:O}|{auth.ConfirmationCode}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickKey));
            var computedSignature = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign)));

            return await Task.FromResult(computedSignature == auth.LickSignature);
        }

        private VisibilityState DetermineTargetVisibilityState(TransactionUnified tx, KrptMode mode)
        {
            if (mode == KrptMode.GOD_MODE)
            {
                return VisibilityState.Spendable;
            }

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

        private LickLevel ParseLickLevel(string level) => level.ToLower() switch
        {
            "sovereign" => LickLevel.Sovereign,
            "universal" => LickLevel.Universal,
            _ => LickLevel.Standard
        };

        private OmniViewReport CreateOmniViewReport(
            List<TransactionUnified> transactions,
            KrptPayload payload,
            KrptSummary summary)
        {
            var report = new OmniViewReport
            {
                ReportId = summary.JobRunId,
                GeneratedAt = DateTime.UtcNow,
                DateFrom = payload.Parameters.DateFrom,
                DateTo = payload.Parameters.DateTo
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

            return report;
        }

        private async Task PublishKrptSummaryAsync(KrptSummary summary, CancellationToken ct)
        {
            if (_serviceBusClient == null) return;

            try
            {
                var sender = _serviceBusClient.CreateSender("krpt.summaries");
                var message = new ServiceBusMessage(JsonSerializer.Serialize(summary))
                {
                    ContentType = "application/json",
                    Subject = "OMNIVIEW_SWEEP_SUMMARY",
                    CorrelationId = summary.KrptId
                };

                await sender.SendMessageAsync(message, ct);
                await sender.DisposeAsync();

                _logger.LogInformation("Published KRPT summary for job: {JobRunId}", summary.JobRunId);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to publish KRPT summary");
            }
        }

        private Task ProcessErrorAsync(ProcessErrorEventArgs args)
        {
            _logger.LogError(args.Exception, "Error in KRPT processor. Source: {Source}", args.ErrorSource);
            return Task.CompletedTask;
        }

        private async Task StopProcessorAsync()
        {
            if (_krptProcessor != null)
            {
                await _krptProcessor.StopProcessingAsync();
                await _krptProcessor.DisposeAsync();
            }

            if (_serviceBusClient != null)
            {
                await _serviceBusClient.DisposeAsync();
            }

            _logger.LogInformation("KRPT Listener stopped");
        }

        public KrptSummary? GetJobSummary(string jobRunId)
        {
            _jobHistory.TryGetValue(jobRunId, out var summary);
            return summary;
        }

        public IReadOnlyList<KrptSummary> GetJobHistory(int take = 100)
        {
            return _jobHistory.Values
                .OrderByDescending(s => s.StartedAt)
                .Take(take)
                .ToList();
        }
    }
}

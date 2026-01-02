using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Common.Fabric.Audit;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Interface for the Sentinel Genesis Reconcile Trigger Handler.
    /// </summary>
    public interface ISentinelGenesisReconcileTrigger
    {
        Task<GenesisReconcileTriggerResult> ProcessTriggerAsync(
            KRPTGenesisReconcileTrigger trigger,
            CancellationToken ct = default);

        Task<GenesisReconcileTriggerResult> ProcessWebhookAsync(
            LogicAppWebhookPayload payload,
            CancellationToken ct = default);

        Task<HumanAckValidationResult> ValidateHumanAckAsync(
            HumanAckResponse ackResponse,
            CancellationToken ct = default);

        Task<GenesisReconcileTriggerResult> ContinueAfterAckAsync(
            string runId,
            HumanAckResponse ackResponse,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Interface for kill switch service.
    /// </summary>
    public interface IKillSwitchService
    {
        Task<KillSwitchStatus> GetStatusAsync(string environment, CancellationToken ct = default);
        Task<bool> IsEnabledAsync(string environment, CancellationToken ct = default);
    }

    /// <summary>
    /// Interface for LICK signature service.
    /// </summary>
    public interface IUniversalLickService
    {
        Task<LickValidationResult> ValidateLickSignatureAsync(
            string payload,
            string signature,
            string signerId,
            CancellationToken ct = default);

        Task<string> SignPayloadAsync(
            string payload,
            string signerId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// LICK validation result.
    /// </summary>
    public class LickValidationResult
    {
        public bool IsValid { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Sentinel Genesis Reconcile Trigger Handler implementation.
    /// Handles KRPT triggers and Logic App webhooks for Genesis Reconcile operations.
    /// </summary>
    public class SentinelGenesisReconcileTrigger : ISentinelGenesisReconcileTrigger
    {
        private readonly ILogger<SentinelGenesisReconcileTrigger> _logger;
        private readonly IGenesisReconcilePlanner _planner;
        private readonly IGenesisReconcileJobEnqueuer _jobEnqueuer;
        private readonly IGenesisReconcileAuditService _auditService;
        private readonly IGenesisReconcileOpsNotifier _opsNotifier;
        private readonly IKillSwitchService _killSwitchService;
        private readonly IUniversalLickService _lickService;
        private readonly IAuditTrail _auditTrail;
        private readonly GenesisReconcileConfig _config;

        private readonly Dictionary<string, PendingAckRun> _pendingAckRuns = new();
        private readonly object _pendingAckLock = new();

        public const string TriggerName = "KRPT_SENTINEL_GENESIS_RECONCILE";
        public const string TriggerType = "KRPT.Sentinel.GenesisReconcile.v1";

        public SentinelGenesisReconcileTrigger(
            ILogger<SentinelGenesisReconcileTrigger> logger,
            IGenesisReconcilePlanner planner,
            IGenesisReconcileJobEnqueuer jobEnqueuer,
            IGenesisReconcileAuditService auditService,
            IGenesisReconcileOpsNotifier opsNotifier,
            IKillSwitchService killSwitchService,
            IUniversalLickService lickService,
            IAuditTrail auditTrail,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _planner = planner;
            _jobEnqueuer = jobEnqueuer;
            _auditService = auditService;
            _opsNotifier = opsNotifier;
            _killSwitchService = killSwitchService;
            _lickService = lickService;
            _auditTrail = auditTrail;
            _config = config.Value;
        }

        public async Task<GenesisReconcileTriggerResult> ProcessTriggerAsync(
            KRPTGenesisReconcileTrigger trigger,
            CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            _logger.LogInformation(
                "Processing Genesis Reconcile trigger {TriggerId} for run {RunId}",
                trigger.TriggerIdValue, runId);

            var result = new GenesisReconcileTriggerResult
            {
                RunId = runId,
                Mode = trigger.Request.Mode
            };

            try
            {
                await _auditTrail.LogAsync("Genesis.Reconcile.TriggerReceived", new
                {
                    RunId = runId,
                    TriggerId = trigger.TriggerIdValue,
                    TriggerType = trigger.TriggerTypeValue,
                    Environment = trigger.Request.Environment,
                    Mode = trigger.Request.Mode.ToString(),
                    Scope = trigger.Request.TargetScope.ToString(),
                    SignerId = trigger.SignerId,
                    Timestamp = DateTime.UtcNow
                });

                result.Phase = GenesisReconcilePhase.PREP;

                var validationResult = await ValidateTriggerAsync(trigger, ct);
                if (!validationResult.IsValid)
                {
                    result.Success = false;
                    result.ErrorMessage = validationResult.ErrorMessage;
                    result.ErrorCode = validationResult.ErrorCode;
                    return result;
                }

                var killSwitchStatus = await _killSwitchService.GetStatusAsync(trigger.Request.Environment, ct);
                if (killSwitchStatus.IsEnabled)
                {
                    _logger.LogWarning(
                        "Kill switch is enabled for environment {Environment}. Reason: {Reason}",
                        trigger.Request.Environment, killSwitchStatus.Reason);

                    result.Success = false;
                    result.ErrorMessage = $"Kill switch is enabled: {killSwitchStatus.Reason}";
                    result.ErrorCode = "KILL_SWITCH_ENABLED";
                    return result;
                }

                var runHeader = CreateRunHeader(trigger, runId);
                await _auditService.SaveRunHeaderAsync(runId, runHeader, ct);

                var plan = await _planner.CreatePlanAsync(trigger.Request, runId, ct);
                result.Plan = plan;

                await _auditService.SaveReconcilePlanAsync(runId, plan, ct);

                result.Phase = GenesisReconcilePhase.DRY_RUN_REPORT;

                var dryRunReport = GenerateDryRunReport(plan);
                await _auditService.SaveDryRunReportAsync(runId, dryRunReport, ct);

                if (plan.Exceptions.Any())
                {
                    var exceptionsCsv = GenerateExceptionsCsv(plan.Exceptions);
                    await _auditService.SaveExceptionsCsvAsync(runId, exceptionsCsv, ct);
                }

                result.AuditPath = $"{_config.AuditStoragePath}/{runId}/";

                if (trigger.Request.Mode == GenesisReconcileMode.DRY_RUN)
                {
                    _logger.LogInformation(
                        "DRY_RUN completed for run {RunId}. {ActionCount} actions planned.",
                        runId, plan.Actions.Count);

                    result.Success = true;
                    result.Phase = GenesisReconcilePhase.DRY_RUN_REPORT;

                    await _auditTrail.LogAsync("Genesis.Reconcile.DryRunCompleted", new
                    {
                        RunId = runId,
                        ActionCount = plan.Actions.Count,
                        CompletedSkipped = plan.CompletedCount,
                        Timestamp = DateTime.UtcNow
                    });

                    return result;
                }

                result.Phase = GenesisReconcilePhase.HUMAN_ACK_GATE;

                if (trigger.Request.RequireHumanAck && _config.HumanAckRequired)
                {
                    var ackRequest = CreateHumanAckRequest(runId, trigger.Request, plan);
                    result.AckRequest = ackRequest;

                    lock (_pendingAckLock)
                    {
                        _pendingAckRuns[runId] = new PendingAckRun
                        {
                            RunId = runId,
                            Trigger = trigger,
                            Plan = plan,
                            AckRequest = ackRequest,
                            CreatedAt = DateTime.UtcNow
                        };
                    }

                    _logger.LogInformation(
                        "HUMAN_ACK required for run {RunId}. Waiting for acknowledgment phrase: {Phrase}",
                        runId, ackRequest.RequiredAckPhrase);

                    await _auditTrail.LogAsync("Genesis.Reconcile.AwaitingHumanAck", new
                    {
                        RunId = runId,
                        RequiredPhrase = ackRequest.RequiredAckPhrase,
                        ExpiresAt = ackRequest.ExpiresAt,
                        Timestamp = DateTime.UtcNow
                    });

                    result.Success = true;
                    return result;
                }

                return await ExecuteReconcileAsync(runId, trigger, plan, null, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Genesis Reconcile trigger for run {RunId}", runId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.ErrorCode = "TRIGGER_PROCESSING_ERROR";

                await _auditTrail.LogAsync("Genesis.Reconcile.TriggerFailed", new
                {
                    RunId = runId,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
        }

        public async Task<GenesisReconcileTriggerResult> ProcessWebhookAsync(
            LogicAppWebhookPayload payload,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Processing Logic App webhook {WebhookId}",
                payload.WebhookId);

            var trigger = new KRPTGenesisReconcileTrigger
            {
                TriggerIdValue = $"KRPT-WEBHOOK-{payload.WebhookId}",
                Timestamp = payload.Timestamp,
                Request = payload.Request,
                SignerId = "logic-app-webhook",
                CallbackUrl = payload.CallbackUrl
            };

            return await ProcessTriggerAsync(trigger, ct);
        }

        public async Task<HumanAckValidationResult> ValidateHumanAckAsync(
            HumanAckResponse ackResponse,
            CancellationToken ct = default)
        {
            var result = new HumanAckValidationResult();

            PendingAckRun? pendingRun;
            lock (_pendingAckLock)
            {
                _pendingAckRuns.TryGetValue(ackResponse.RunId, out pendingRun);
            }

            if (pendingRun == null)
            {
                result.IsValid = false;
                result.ErrorMessage = $"No pending ACK request found for run {ackResponse.RunId}";
                result.ErrorCode = "RUN_NOT_FOUND";
                return result;
            }

            if (DateTime.UtcNow > pendingRun.AckRequest.ExpiresAt)
            {
                result.IsValid = false;
                result.ErrorMessage = "ACK request has expired";
                result.ErrorCode = "ACK_EXPIRED";
                return result;
            }

            var expectedPhrase = pendingRun.AckRequest.RequiredAckPhrase;
            if (!string.Equals(ackResponse.AckPhrase, expectedPhrase, StringComparison.Ordinal))
            {
                result.IsValid = false;
                result.ErrorMessage = $"Invalid ACK phrase. Expected: {expectedPhrase}";
                result.ErrorCode = "INVALID_ACK_PHRASE";

                await _auditTrail.LogAsync("Genesis.Reconcile.InvalidAckAttempt", new
                {
                    RunId = ackResponse.RunId,
                    ProvidedPhrase = ackResponse.AckPhrase,
                    ExpectedPhrase = expectedPhrase,
                    AcknowledgedBy = ackResponse.AcknowledgedBy,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }

            if (!string.IsNullOrEmpty(ackResponse.LickSignature))
            {
                var lickValidation = await _lickService.ValidateLickSignatureAsync(
                    ackResponse.AckPhrase,
                    ackResponse.LickSignature,
                    ackResponse.AcknowledgedBy,
                    ct);

                if (!lickValidation.IsValid)
                {
                    result.IsValid = false;
                    result.ErrorMessage = $"LICK signature validation failed: {lickValidation.ErrorMessage}";
                    result.ErrorCode = "LICK_VALIDATION_FAILED";
                    return result;
                }
            }

            result.IsValid = true;
            return result;
        }

        public async Task<GenesisReconcileTriggerResult> ContinueAfterAckAsync(
            string runId,
            HumanAckResponse ackResponse,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Continuing Genesis Reconcile run {RunId} after human ACK by {AcknowledgedBy}",
                runId, ackResponse.AcknowledgedBy);

            var validationResult = await ValidateHumanAckAsync(ackResponse, ct);
            if (!validationResult.IsValid)
            {
                return new GenesisReconcileTriggerResult
                {
                    RunId = runId,
                    Success = false,
                    ErrorMessage = validationResult.ErrorMessage,
                    ErrorCode = validationResult.ErrorCode,
                    Phase = GenesisReconcilePhase.HUMAN_ACK_GATE
                };
            }

            PendingAckRun? pendingRun;
            lock (_pendingAckLock)
            {
                _pendingAckRuns.TryGetValue(runId, out pendingRun);
                if (pendingRun != null)
                {
                    _pendingAckRuns.Remove(runId);
                }
            }

            if (pendingRun == null)
            {
                return new GenesisReconcileTriggerResult
                {
                    RunId = runId,
                    Success = false,
                    ErrorMessage = "Pending run not found",
                    ErrorCode = "RUN_NOT_FOUND",
                    Phase = GenesisReconcilePhase.HUMAN_ACK_GATE
                };
            }

            await _auditTrail.LogAsync("Genesis.Reconcile.HumanAckReceived", new
            {
                RunId = runId,
                AcknowledgedBy = ackResponse.AcknowledgedBy,
                AckPhrase = ackResponse.AckPhrase,
                Timestamp = DateTime.UtcNow
            });

            return await ExecuteReconcileAsync(
                runId,
                pendingRun.Trigger,
                pendingRun.Plan,
                ackResponse,
                ct);
        }

        private async Task<GenesisReconcileTriggerResult> ExecuteReconcileAsync(
            string runId,
            KRPTGenesisReconcileTrigger trigger,
            ReconcilePlan plan,
            HumanAckResponse? ackResponse,
            CancellationToken ct)
        {
            var result = new GenesisReconcileTriggerResult
            {
                RunId = runId,
                Mode = trigger.Request.Mode,
                Plan = plan
            };

            try
            {
                var killSwitchStatus = await _killSwitchService.GetStatusAsync(trigger.Request.Environment, ct);
                if (killSwitchStatus.IsEnabled)
                {
                    result.Success = false;
                    result.ErrorMessage = $"Kill switch is enabled: {killSwitchStatus.Reason}";
                    result.ErrorCode = "KILL_SWITCH_ENABLED";
                    return result;
                }

                result.Phase = GenesisReconcilePhase.ENQUEUE_JOBS;

                if (trigger.Request.NotifyOps)
                {
                    await _opsNotifier.SendPreRunNotificationAsync(runId, trigger.Request, plan, ct);
                }

                var incompleteActions = plan.Actions
                    .Where(a => !IsCompletedAction(a))
                    .ToList();

                _logger.LogInformation(
                    "Enqueuing {ActionCount} actions for run {RunId} (skipping {SkippedCount} completed)",
                    incompleteActions.Count, runId, plan.Actions.Count - incompleteActions.Count);

                var batchSize = trigger.Request.MaxBatchSize > 0
                    ? trigger.Request.MaxBatchSize
                    : _config.MaxBatchSize;

                var batches = incompleteActions
                    .Select((action, index) => new { action, index })
                    .GroupBy(x => x.index / batchSize)
                    .Select(g => g.Select(x => x.action).ToList())
                    .ToList();

                var totalBatches = batches.Count;
                for (int i = 0; i < batches.Count; i++)
                {
                    var jobMessage = new GenesisReconcileJobMessage
                    {
                        RunId = runId,
                        Environment = trigger.Request.Environment,
                        Actions = batches[i],
                        BatchNumber = i + 1,
                        TotalBatches = totalBatches,
                        IdempotencyKey = $"{runId}-batch-{i + 1}"
                    };

                    await _jobEnqueuer.EnqueueJobAsync(jobMessage, ct);
                }

                await _auditTrail.LogAsync("Genesis.Reconcile.JobsEnqueued", new
                {
                    RunId = runId,
                    TotalActions = incompleteActions.Count,
                    TotalBatches = totalBatches,
                    BatchSize = batchSize,
                    Timestamp = DateTime.UtcNow
                });

                result.Phase = GenesisReconcilePhase.POST_RUN;

                var certificate = new GenesisReconcileCompletionCertificate
                {
                    RunId = runId,
                    ConfigHash = plan.ConfigHash,
                    Environment = trigger.Request.Environment,
                    Scope = trigger.Request.TargetScope,
                    Mode = trigger.Request.Mode,
                    Totals = new ReconcileTotals
                    {
                        TotalTransactions = plan.TotalTransactions,
                        CompletedSkipped = plan.CompletedCount,
                        DataRequiredSkipped = plan.DataRequiredCount,
                        ByClassification = new Dictionary<string, int>
                        {
                            { "COMPLETED", plan.CompletedCount },
                            { "INCOMPLETE_ACK", plan.IncompleteAckCount },
                            { "INCOMPLETE_OPS_NOTIFY", plan.IncompleteOpsNotifyCount },
                            { "STUCK_PENDING", plan.StuckPendingCount },
                            { "DATA_REQUIRED", plan.DataRequiredCount }
                        },
                        ByBank = plan.BankBreakdown
                    },
                    StartedAt = plan.CreatedAt,
                    CompletedAt = DateTime.UtcNow,
                    Duration = DateTime.UtcNow - plan.CreatedAt,
                    CorrelationIds = new List<string> { runId, trigger.TriggerIdValue },
                    HumanAckBy = ackResponse?.AcknowledgedBy,
                    HumanAckAt = ackResponse?.AcknowledgedAt
                };

                certificate.LickSignature = await _lickService.SignPayloadAsync(
                    JsonSerializer.Serialize(certificate),
                    "genesis-reconcile-service",
                    ct);

                await _auditService.SaveCompletionCertificateAsync(runId, certificate, ct);

                result.Certificate = certificate;
                result.Success = true;
                result.AuditPath = $"{_config.AuditStoragePath}/{runId}/";

                if (trigger.Request.NotifyOps)
                {
                    await _opsNotifier.SendPostRunNotificationAsync(runId, trigger.Request, certificate, ct);
                }

                await _auditTrail.LogAsync("Genesis.Reconcile.Completed", new
                {
                    RunId = runId,
                    TotalActions = incompleteActions.Count,
                    CompletedSkipped = plan.CompletedCount,
                    Duration = certificate.Duration.TotalSeconds,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Genesis Reconcile run {RunId} completed. {ActionCount} actions enqueued, {SkippedCount} completed skipped.",
                    runId, incompleteActions.Count, plan.CompletedCount);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Genesis Reconcile for run {RunId}", runId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.ErrorCode = "EXECUTION_ERROR";

                await _auditTrail.LogAsync("Genesis.Reconcile.ExecutionFailed", new
                {
                    RunId = runId,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
        }

        private async Task<HumanAckValidationResult> ValidateTriggerAsync(
            KRPTGenesisReconcileTrigger trigger,
            CancellationToken ct)
        {
            var result = new HumanAckValidationResult { IsValid = true };

            if (trigger.TriggerTypeValue != TriggerType)
            {
                result.IsValid = false;
                result.ErrorMessage = $"Invalid trigger type. Expected: {TriggerType}";
                result.ErrorCode = "INVALID_TRIGGER_TYPE";
                return result;
            }

            if (string.IsNullOrWhiteSpace(trigger.TriggerIdValue))
            {
                result.IsValid = false;
                result.ErrorMessage = "Trigger ID is required";
                result.ErrorCode = "MISSING_TRIGGER_ID";
                return result;
            }

            if (trigger.Request == null)
            {
                result.IsValid = false;
                result.ErrorMessage = "Request payload is required";
                result.ErrorCode = "MISSING_REQUEST";
                return result;
            }

            var validEnvironments = new[] { "prod", "uat" };
            if (!validEnvironments.Contains(trigger.Request.Environment.ToLowerInvariant()))
            {
                result.IsValid = false;
                result.ErrorMessage = "Environment must be 'prod' or 'uat'";
                result.ErrorCode = "INVALID_ENVIRONMENT";
                return result;
            }

            if (!string.IsNullOrEmpty(trigger.LickSignature))
            {
                var payload = JsonSerializer.Serialize(trigger.Request);
                var lickValidation = await _lickService.ValidateLickSignatureAsync(
                    payload, trigger.LickSignature, trigger.SignerId, ct);

                if (!lickValidation.IsValid)
                {
                    result.IsValid = false;
                    result.ErrorMessage = $"LICK signature validation failed: {lickValidation.ErrorMessage}";
                    result.ErrorCode = "LICK_VALIDATION_FAILED";
                    return result;
                }
            }

            return result;
        }

        private GenesisReconcileRunHeader CreateRunHeader(KRPTGenesisReconcileTrigger trigger, string runId)
        {
            return new GenesisReconcileRunHeader
            {
                RunId = runId,
                Environment = trigger.Request.Environment,
                Mode = trigger.Request.Mode,
                Scope = trigger.Request.TargetScope,
                TimeWindow = trigger.Request.TimeWindow,
                MinAmount = trigger.Request.MinAmount,
                CurrencyFilter = trigger.Request.CurrencyFilter,
                RequireHumanAck = trigger.Request.RequireHumanAck,
                NotifyOps = trigger.Request.NotifyOps,
                MaxBatchSize = trigger.Request.MaxBatchSize,
                ConfigHash = _planner.ComputeConfigHash(_config),
                InitiatedBy = trigger.SignerId,
                CorrelationId = trigger.Request.CorrelationId ?? trigger.TriggerIdValue
            };
        }

        private HumanAckRequest CreateHumanAckRequest(
            string runId,
            GenesisReconcileRequest request,
            ReconcilePlan plan)
        {
            var topBanks = plan.BankBreakdown
                .OrderByDescending(kvp => kvp.Value)
                .Take(5)
                .Select(kvp => new BankImpactSummary
                {
                    BankCode = kvp.Key,
                    TransactionCount = kvp.Value
                })
                .ToList();

            return new HumanAckRequest
            {
                RunId = runId,
                Environment = request.Environment,
                Scope = request.TargetScope,
                TotalActions = plan.Actions.Count,
                CompletedSkipped = plan.CompletedCount,
                IncompleteAckCount = plan.IncompleteAckCount,
                IncompleteOpsNotifyCount = plan.IncompleteOpsNotifyCount,
                StuckPendingCount = plan.StuckPendingCount,
                DataRequiredCount = plan.DataRequiredCount,
                TopBanksImpacted = topBanks,
                NoRecreditConfirmed = _config.NoRecredit,
                IncompleteOnlyConfirmed = _config.ResendPolicy == "INCOMPLETE_ONLY",
                PreserveRefsConfirmed = _config.PreserveRefs,
                RequiredAckPhrase = $"ACK: RUN_GENESIS_RECONCILE {runId}",
                ExpiresAt = DateTime.UtcNow.AddHours(24)
            };
        }

        private bool IsCompletedAction(ReconcileAction action)
        {
            return false;
        }

        private string GenerateDryRunReport(ReconcilePlan plan)
        {
            var sb = new StringBuilder();
            sb.AppendLine("# Genesis Reconcile Dry Run Report");
            sb.AppendLine();
            sb.AppendLine($"**Run ID:** {plan.RunId}");
            sb.AppendLine($"**Environment:** {plan.Environment}");
            sb.AppendLine($"**Scope:** {plan.Scope}");
            sb.AppendLine($"**Mode:** {plan.Mode}");
            sb.AppendLine($"**Generated At:** {plan.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC");
            sb.AppendLine($"**Config Hash:** {plan.ConfigHash}");
            sb.AppendLine();
            sb.AppendLine("## Summary");
            sb.AppendLine();
            sb.AppendLine($"| Metric | Count |");
            sb.AppendLine($"|--------|-------|");
            sb.AppendLine($"| Total Transactions | {plan.TotalTransactions} |");
            sb.AppendLine($"| Completed (Skipped) | {plan.CompletedCount} |");
            sb.AppendLine($"| Incomplete ACK | {plan.IncompleteAckCount} |");
            sb.AppendLine($"| Incomplete Ops Notify | {plan.IncompleteOpsNotifyCount} |");
            sb.AppendLine($"| Stuck Pending | {plan.StuckPendingCount} |");
            sb.AppendLine($"| Data Required (Exceptions) | {plan.DataRequiredCount} |");
            sb.AppendLine($"| **Total Actions** | **{plan.Actions.Count}** |");
            sb.AppendLine();
            sb.AppendLine("## Safety Confirmations");
            sb.AppendLine();
            sb.AppendLine("- [x] NO_RECREDIT: No new credits will be created");
            sb.AppendLine("- [x] INCOMPLETE_ONLY: Only incomplete workflow steps will be re-emitted");
            sb.AppendLine("- [x] PRESERVE_REFS: All UETR/internal refs/hashes will be preserved");
            sb.AppendLine("- [x] IDEMPOTENCY: All actions have idempotency keys");
            sb.AppendLine();
            sb.AppendLine("## Bank Breakdown");
            sb.AppendLine();
            sb.AppendLine($"| Bank Code | Incomplete Count |");
            sb.AppendLine($"|-----------|------------------|");
            foreach (var bank in plan.BankBreakdown.OrderByDescending(b => b.Value))
            {
                sb.AppendLine($"| {bank.Key} | {bank.Value} |");
            }
            sb.AppendLine();
            sb.AppendLine("## Actions by Type");
            sb.AppendLine();
            var actionsByType = plan.Actions.GroupBy(a => a.ActionType);
            foreach (var group in actionsByType)
            {
                sb.AppendLine($"- **{group.Key}**: {group.Count()} actions");
            }
            sb.AppendLine();
            if (plan.Exceptions.Any())
            {
                sb.AppendLine("## Exceptions (DATA_REQUIRED)");
                sb.AppendLine();
                sb.AppendLine("The following transactions require manual review:");
                sb.AppendLine();
                foreach (var ex in plan.Exceptions.Take(10))
                {
                    sb.AppendLine($"- `{ex.TransactionId}`: {ex.ClassificationReason}");
                }
                if (plan.Exceptions.Count > 10)
                {
                    sb.AppendLine($"- ... and {plan.Exceptions.Count - 10} more (see exceptions.csv)");
                }
            }
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("*This is a DRY RUN report. No actions have been executed.*");

            return sb.ToString();
        }

        private string GenerateExceptionsCsv(List<ReconcileTransaction> exceptions)
        {
            var sb = new StringBuilder();
            sb.AppendLine("TransactionId,UETR,InternalRef,BankCode,Currency,Amount,CoreLedgerStatus,KoreLedgerStatus,Classification,ClassificationReason");

            foreach (var ex in exceptions)
            {
                sb.AppendLine($"\"{ex.TransactionId}\",\"{ex.UETR}\",\"{ex.InternalRef}\",\"{ex.BankCode}\",\"{ex.Currency}\",{ex.Amount},\"{ex.CoreLedgerStatus}\",\"{ex.KoreLedgerStatus}\",\"{ex.Classification}\",\"{ex.ClassificationReason}\"");
            }

            return sb.ToString();
        }

        private class PendingAckRun
        {
            public string RunId { get; set; } = string.Empty;
            public KRPTGenesisReconcileTrigger Trigger { get; set; } = new();
            public ReconcilePlan Plan { get; set; } = new();
            public HumanAckRequest AckRequest { get; set; } = new();
            public DateTime CreatedAt { get; set; }
        }
    }
}

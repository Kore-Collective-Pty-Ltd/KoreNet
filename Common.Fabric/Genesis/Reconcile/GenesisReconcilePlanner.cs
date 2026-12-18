using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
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
    /// Interface for the Genesis Reconcile Planner.
    /// </summary>
    public interface IGenesisReconcilePlanner
    {
        Task<ReconcilePlan> CreatePlanAsync(
            GenesisReconcileRequest request,
            string runId,
            CancellationToken ct = default);

        Task<List<ReconcileTransaction>> FetchTransactionsAsync(
            GenesisReconcileRequest request,
            CancellationToken ct = default);

        TransactionClassification ClassifyTransaction(ReconcileTransaction transaction);

        string GenerateIdempotencyKey(
            string transactionId,
            string actionType,
            string? preservedRef,
            string version);

        string ComputeConfigHash(GenesisReconcileConfig config);
    }

    /// <summary>
    /// Interface for CoreLedger data access.
    /// </summary>
    public interface ICoreLedgerDataService
    {
        Task<List<CoreLedgerTransaction>> GetTransactionsAsync(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Interface for KoreLedger data access.
    /// </summary>
    public interface IKoreLedgerDataService
    {
        Task<List<KoreLedgerTransaction>> GetTransactionsAsync(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct = default);
    }

    /// <summary>
    /// CoreLedger transaction record.
    /// </summary>
    public class CoreLedgerTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? InternalRef { get; set; }
        public string? Hash { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool HasBankAck { get; set; }
        public string? WorkflowStage { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// KoreLedger transaction record.
    /// </summary>
    public class KoreLedgerTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? InternalRef { get; set; }
        public string? Hash { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool HasOpsNotification { get; set; }
        public string? WorkflowStage { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Genesis Reconcile Planner implementation.
    /// Joins CoreLedger + KoreLedger data, classifies transactions, and generates reconciliation plans.
    /// </summary>
    public class GenesisReconcilePlanner : IGenesisReconcilePlanner
    {
        private readonly ILogger<GenesisReconcilePlanner> _logger;
        private readonly ICoreLedgerDataService _coreLedgerService;
        private readonly IKoreLedgerDataService _koreLedgerService;
        private readonly IAuditTrail _auditTrail;
        private readonly GenesisReconcileConfig _config;

        private const string IdempotencyVersion = "v1";

        public GenesisReconcilePlanner(
            ILogger<GenesisReconcilePlanner> logger,
            ICoreLedgerDataService coreLedgerService,
            IKoreLedgerDataService koreLedgerService,
            IAuditTrail auditTrail,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _coreLedgerService = coreLedgerService;
            _koreLedgerService = koreLedgerService;
            _auditTrail = auditTrail;
            _config = config.Value;
        }

        public async Task<ReconcilePlan> CreatePlanAsync(
            GenesisReconcileRequest request,
            string runId,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Creating reconcile plan for run {RunId}, environment {Environment}, scope {Scope}",
                runId, request.Environment, request.TargetScope);

            var plan = new ReconcilePlan
            {
                RunId = runId,
                Environment = request.Environment,
                Scope = request.TargetScope,
                Mode = request.Mode,
                ConfigHash = ComputeConfigHash(_config)
            };

            try
            {
                var transactions = await FetchTransactionsAsync(request, ct);
                plan.TotalTransactions = transactions.Count;

                _logger.LogInformation(
                    "Fetched {Count} transactions for reconciliation",
                    transactions.Count);

                foreach (var txn in transactions)
                {
                    txn.Classification = ClassifyTransaction(txn);

                    switch (txn.Classification)
                    {
                        case TransactionClassification.COMPLETED:
                            plan.CompletedCount++;
                            break;

                        case TransactionClassification.INCOMPLETE_ACK:
                            plan.IncompleteAckCount++;
                            plan.Actions.Add(CreateResendAckAction(txn, runId));
                            break;

                        case TransactionClassification.INCOMPLETE_OPS_NOTIFY:
                            plan.IncompleteOpsNotifyCount++;
                            plan.Actions.Add(CreateResendOpsNotifyAction(txn, runId));
                            break;

                        case TransactionClassification.STUCK_PENDING:
                            plan.StuckPendingCount++;
                            plan.Actions.Add(CreateResumeWorkflowAction(txn, runId));
                            break;

                        case TransactionClassification.DATA_REQUIRED:
                            plan.DataRequiredCount++;
                            plan.Exceptions.Add(txn);
                            break;
                    }

                    if (!plan.BankBreakdown.ContainsKey(txn.BankCode))
                    {
                        plan.BankBreakdown[txn.BankCode] = 0;
                    }
                    if (txn.Classification != TransactionClassification.COMPLETED)
                    {
                        plan.BankBreakdown[txn.BankCode]++;
                    }
                }

                await _auditTrail.LogAsync("Genesis.Reconcile.PlanCreated", new
                {
                    RunId = runId,
                    plan.TotalTransactions,
                    plan.CompletedCount,
                    plan.IncompleteAckCount,
                    plan.IncompleteOpsNotifyCount,
                    plan.StuckPendingCount,
                    plan.DataRequiredCount,
                    ActionCount = plan.Actions.Count,
                    ExceptionCount = plan.Exceptions.Count,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Reconcile plan created: {TotalTxns} total, {Completed} completed, {Actions} actions, {Exceptions} exceptions",
                    plan.TotalTransactions, plan.CompletedCount, plan.Actions.Count, plan.Exceptions.Count);

                return plan;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating reconcile plan for run {RunId}", runId);
                throw;
            }
        }

        public async Task<List<ReconcileTransaction>> FetchTransactionsAsync(
            GenesisReconcileRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Fetching transactions from CoreLedger and KoreLedger for environment {Environment}",
                request.Environment);

            var coreLedgerTask = _coreLedgerService.GetTransactionsAsync(
                request.Environment,
                request.TargetScope,
                request.TimeWindow,
                request.MinAmount,
                request.CurrencyFilter,
                ct);

            var koreLedgerTask = _koreLedgerService.GetTransactionsAsync(
                request.Environment,
                request.TargetScope,
                request.TimeWindow,
                request.MinAmount,
                request.CurrencyFilter,
                ct);

            await Task.WhenAll(coreLedgerTask, koreLedgerTask);

            var coreLedgerTxns = await coreLedgerTask;
            var koreLedgerTxns = await koreLedgerTask;

            _logger.LogInformation(
                "Fetched {CoreCount} from CoreLedger, {KoreCount} from KoreLedger",
                coreLedgerTxns.Count, koreLedgerTxns.Count);

            return JoinTransactions(coreLedgerTxns, koreLedgerTxns);
        }

        private List<ReconcileTransaction> JoinTransactions(
            List<CoreLedgerTransaction> coreTxns,
            List<KoreLedgerTransaction> koreTxns)
        {
            var result = new List<ReconcileTransaction>();
            var koreTxnMap = koreTxns.ToDictionary(t => t.TransactionId, t => t);

            foreach (var coreTxn in coreTxns)
            {
                var reconcileTxn = new ReconcileTransaction
                {
                    TransactionId = coreTxn.TransactionId,
                    UETR = coreTxn.UETR,
                    InternalRef = coreTxn.InternalRef,
                    Hash = coreTxn.Hash,
                    BankCode = coreTxn.BankCode,
                    Currency = coreTxn.Currency,
                    Amount = coreTxn.Amount,
                    CreatedAt = coreTxn.CreatedAt,
                    CompletedAt = coreTxn.CompletedAt,
                    CoreLedgerStatus = coreTxn.Status,
                    HasBankAck = coreTxn.HasBankAck,
                    WorkflowStage = coreTxn.WorkflowStage,
                    Metadata = coreTxn.Metadata
                };

                if (koreTxnMap.TryGetValue(coreTxn.TransactionId, out var koreTxn))
                {
                    reconcileTxn.KoreLedgerStatus = koreTxn.Status;
                    reconcileTxn.HasOpsNotification = koreTxn.HasOpsNotification;

                    if (string.IsNullOrEmpty(reconcileTxn.WorkflowStage))
                    {
                        reconcileTxn.WorkflowStage = koreTxn.WorkflowStage;
                    }

                    foreach (var kvp in koreTxn.Metadata)
                    {
                        if (!reconcileTxn.Metadata.ContainsKey(kvp.Key))
                        {
                            reconcileTxn.Metadata[kvp.Key] = kvp.Value;
                        }
                    }
                }

                result.Add(reconcileTxn);
            }

            foreach (var koreTxn in koreTxns)
            {
                if (!coreTxns.Any(c => c.TransactionId == koreTxn.TransactionId))
                {
                    result.Add(new ReconcileTransaction
                    {
                        TransactionId = koreTxn.TransactionId,
                        UETR = koreTxn.UETR,
                        InternalRef = koreTxn.InternalRef,
                        Hash = koreTxn.Hash,
                        BankCode = koreTxn.BankCode,
                        Currency = koreTxn.Currency,
                        Amount = koreTxn.Amount,
                        CreatedAt = koreTxn.CreatedAt,
                        CompletedAt = koreTxn.CompletedAt,
                        KoreLedgerStatus = koreTxn.Status,
                        HasOpsNotification = koreTxn.HasOpsNotification,
                        WorkflowStage = koreTxn.WorkflowStage,
                        Metadata = koreTxn.Metadata,
                        Classification = TransactionClassification.DATA_REQUIRED,
                        ClassificationReason = "Transaction exists in KoreLedger but not in CoreLedger"
                    });
                }
            }

            return result;
        }

        public TransactionClassification ClassifyTransaction(ReconcileTransaction transaction)
        {
            if (IsCompleted(transaction))
            {
                transaction.ClassificationReason = "Transaction fully completed with all acknowledgments";
                return TransactionClassification.COMPLETED;
            }

            if (IsMissingRequiredData(transaction))
            {
                transaction.ClassificationReason = "Transaction missing required data for processing";
                return TransactionClassification.DATA_REQUIRED;
            }

            if (!transaction.HasBankAck)
            {
                transaction.ClassificationReason = "Missing bank acknowledgment";
                return TransactionClassification.INCOMPLETE_ACK;
            }

            if (!transaction.HasOpsNotification)
            {
                transaction.ClassificationReason = "Missing ops notification";
                return TransactionClassification.INCOMPLETE_OPS_NOTIFY;
            }

            if (IsStuckPending(transaction))
            {
                transaction.ClassificationReason = $"Stuck in pending state at workflow stage: {transaction.WorkflowStage}";
                return TransactionClassification.STUCK_PENDING;
            }

            transaction.ClassificationReason = "Transaction fully completed";
            return TransactionClassification.COMPLETED;
        }

        private bool IsCompleted(ReconcileTransaction transaction)
        {
            var completedStatuses = new[] { "COMPLETED", "SETTLED", "POSTED", "FINAL", "SYNCED", "ANCHORED", "VERIFIED" };

            var coreCompleted = !string.IsNullOrEmpty(transaction.CoreLedgerStatus) &&
                               completedStatuses.Any(s => transaction.CoreLedgerStatus.Contains(s, StringComparison.OrdinalIgnoreCase));

            var koreCompleted = !string.IsNullOrEmpty(transaction.KoreLedgerStatus) &&
                               completedStatuses.Any(s => transaction.KoreLedgerStatus.Contains(s, StringComparison.OrdinalIgnoreCase));

            return coreCompleted && koreCompleted && transaction.HasBankAck && transaction.HasOpsNotification;
        }

        private bool IsMissingRequiredData(ReconcileTransaction transaction)
        {
            if (string.IsNullOrEmpty(transaction.TransactionId))
                return true;

            if (string.IsNullOrEmpty(transaction.BankCode))
                return true;

            if (transaction.Amount <= 0)
                return true;

            if (string.IsNullOrEmpty(transaction.Currency))
                return true;

            if (string.IsNullOrEmpty(transaction.CoreLedgerStatus) && string.IsNullOrEmpty(transaction.KoreLedgerStatus))
                return true;

            return false;
        }

        private bool IsStuckPending(ReconcileTransaction transaction)
        {
            var pendingStatuses = new[] { "PENDING", "PROCESSING", "IN_PROGRESS", "WAITING" };

            var isPending = (!string.IsNullOrEmpty(transaction.CoreLedgerStatus) &&
                            pendingStatuses.Any(s => transaction.CoreLedgerStatus.Contains(s, StringComparison.OrdinalIgnoreCase))) ||
                           (!string.IsNullOrEmpty(transaction.KoreLedgerStatus) &&
                            pendingStatuses.Any(s => transaction.KoreLedgerStatus.Contains(s, StringComparison.OrdinalIgnoreCase)));

            if (!isPending)
                return false;

            var incompleteWorkflowStages = new[] { "INIT", "VALIDATE", "ROUTE", "EXECUTE", "CONFIRM", "NOTIFY" };
            var hasIncompleteWorkflow = !string.IsNullOrEmpty(transaction.WorkflowStage) &&
                                       incompleteWorkflowStages.Any(s => transaction.WorkflowStage.Contains(s, StringComparison.OrdinalIgnoreCase));

            return hasIncompleteWorkflow;
        }

        private ReconcileAction CreateResendAckAction(ReconcileTransaction txn, string runId)
        {
            var actionType = "RESEND_BANK_ACK";
            return new ReconcileAction
            {
                ActionId = $"{runId}-{txn.TransactionId}-{actionType}",
                TransactionId = txn.TransactionId,
                ActionType = actionType,
                IdempotencyKey = GenerateIdempotencyKey(txn.TransactionId, actionType, txn.UETR ?? txn.InternalRef, IdempotencyVersion),
                UETR = txn.UETR,
                InternalRef = txn.InternalRef,
                PreservedHash = txn.Hash,
                Payload = new Dictionary<string, object>
                {
                    { "transactionId", txn.TransactionId },
                    { "bankCode", txn.BankCode },
                    { "currency", txn.Currency },
                    { "amount", txn.Amount },
                    { "uetr", txn.UETR ?? string.Empty },
                    { "internalRef", txn.InternalRef ?? string.Empty },
                    { "preservedHash", txn.Hash ?? string.Empty },
                    { "action", "resend_ack_request" }
                },
                Priority = 1
            };
        }

        private ReconcileAction CreateResendOpsNotifyAction(ReconcileTransaction txn, string runId)
        {
            var actionType = "RESEND_OPS_NOTIFY";
            return new ReconcileAction
            {
                ActionId = $"{runId}-{txn.TransactionId}-{actionType}",
                TransactionId = txn.TransactionId,
                ActionType = actionType,
                IdempotencyKey = GenerateIdempotencyKey(txn.TransactionId, actionType, txn.UETR ?? txn.InternalRef, IdempotencyVersion),
                UETR = txn.UETR,
                InternalRef = txn.InternalRef,
                PreservedHash = txn.Hash,
                Payload = new Dictionary<string, object>
                {
                    { "transactionId", txn.TransactionId },
                    { "bankCode", txn.BankCode },
                    { "currency", txn.Currency },
                    { "amount", txn.Amount },
                    { "uetr", txn.UETR ?? string.Empty },
                    { "internalRef", txn.InternalRef ?? string.Empty },
                    { "preservedHash", txn.Hash ?? string.Empty },
                    { "action", "resend_ops_notification" }
                },
                Priority = 2
            };
        }

        private ReconcileAction CreateResumeWorkflowAction(ReconcileTransaction txn, string runId)
        {
            var actionType = "RESUME_WORKFLOW";
            return new ReconcileAction
            {
                ActionId = $"{runId}-{txn.TransactionId}-{actionType}",
                TransactionId = txn.TransactionId,
                ActionType = actionType,
                IdempotencyKey = GenerateIdempotencyKey(txn.TransactionId, actionType, txn.UETR ?? txn.InternalRef, IdempotencyVersion),
                UETR = txn.UETR,
                InternalRef = txn.InternalRef,
                PreservedHash = txn.Hash,
                Payload = new Dictionary<string, object>
                {
                    { "transactionId", txn.TransactionId },
                    { "bankCode", txn.BankCode },
                    { "currency", txn.Currency },
                    { "amount", txn.Amount },
                    { "uetr", txn.UETR ?? string.Empty },
                    { "internalRef", txn.InternalRef ?? string.Empty },
                    { "preservedHash", txn.Hash ?? string.Empty },
                    { "workflowStage", txn.WorkflowStage ?? string.Empty },
                    { "action", "resume_workflow" }
                },
                Priority = 0
            };
        }

        public string GenerateIdempotencyKey(
            string transactionId,
            string actionType,
            string? preservedRef,
            string version)
        {
            var input = $"{transactionId}|{actionType}|{preservedRef ?? ""}|{version}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        public string ComputeConfigHash(GenesisReconcileConfig config)
        {
            var configJson = JsonSerializer.Serialize(config);
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(configJson));
            return Convert.ToHexString(hashBytes).ToLowerInvariant()[..16];
        }
    }
}

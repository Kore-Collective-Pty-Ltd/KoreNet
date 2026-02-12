using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using RailSync.Module.StateMachine;
using System.Security.Cryptography;

namespace RailSync.Module.Reconciliation
{
    /// <summary>
    /// Reconciliation Engine - Continuous three-way truth computation.
    /// Reconciles Nostro ↔ GL ↔ Sub-ledger and Rail ↔ Ledger.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IReconciliationEngine
    {
        /// <summary>Perform full three-way reconciliation for a payment</summary>
        Task<ReconciliationResult> ReconcilePaymentAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default);

        /// <summary>Reconcile Nostro ↔ GL</summary>
        Task<ReconciliationCheckResult> ReconcileNostroGLAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default);

        /// <summary>Reconcile GL ↔ Sub-ledger</summary>
        Task<ReconciliationCheckResult> ReconcileGLSubledgerAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default);

        /// <summary>Reconcile Rail ↔ Ledger</summary>
        Task<ReconciliationCheckResult> ReconcileRailLedgerAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default);

        /// <summary>Run continuous reconciliation for all pending payments</summary>
        Task<BatchReconciliationResult> RunContinuousReconciliationAsync(
            ReconciliationBatchOptions options,
            CancellationToken cancellationToken = default);

        /// <summary>Detect breaks for a payment</summary>
        Task<List<ReconciliationBreakEntity>> DetectBreaksAsync(
            CanonicalPaymentEntity payment,
            ReconciliationResult reconciliationResult,
            CancellationToken cancellationToken = default);
    }

    /// <summary>Result of a full reconciliation</summary>
    public class ReconciliationResult
    {
        public Guid PaymentId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool IsFullyReconciled { get; set; }
        public ReconciliationCheckResult NostroGLResult { get; set; } = new();
        public ReconciliationCheckResult GLSubledgerResult { get; set; } = new();
        public ReconciliationCheckResult RailLedgerResult { get; set; } = new();
        public List<ReconciliationBreakEntity> Breaks { get; set; } = new();
        public string RecommendedState { get; set; } = RailSyncStates.UNSEEN;
        public DateTime ReconciliationTime { get; set; }
        public TimeSpan Duration { get; set; }
    }

    /// <summary>Result of a single reconciliation check</summary>
    public class ReconciliationCheckResult
    {
        public string CheckType { get; set; } = string.Empty;
        public bool IsReconciled { get; set; }
        public bool HasSourceEvidence { get; set; }
        public bool HasTargetEvidence { get; set; }
        public decimal? SourceAmount { get; set; }
        public decimal? TargetAmount { get; set; }
        public decimal? Variance { get; set; }
        public bool VarianceWithinTolerance { get; set; }
        public string? BreakType { get; set; }
        public string? BreakReason { get; set; }
        public List<string> EvidenceIds { get; set; } = new();
        public Dictionary<string, object?> Details { get; set; } = new();
    }

    /// <summary>Options for batch reconciliation</summary>
    public class ReconciliationBatchOptions
    {
        public int BatchSize { get; set; } = 100;
        public TimeSpan MaxAge { get; set; } = TimeSpan.FromDays(30);
        public string[]? IncludeStates { get; set; }
        public string[]? ExcludeStates { get; set; }
        public string? Corridor { get; set; }
        public bool IncludeReconciled { get; set; } = false;
    }

    /// <summary>Result of batch reconciliation</summary>
    public class BatchReconciliationResult
    {
        public int TotalProcessed { get; set; }
        public int FullyReconciled { get; set; }
        public int PartiallyReconciled { get; set; }
        public int BreaksCreated { get; set; }
        public int BreaksResolved { get; set; }
        public TimeSpan Duration { get; set; }
        public List<ReconciliationResult> Results { get; set; } = new();
    }

    /// <summary>Implementation of IReconciliationEngine</summary>
    public class ReconciliationEngine : IReconciliationEngine
    {
        private readonly INostroBalanceService _nostroService;
        private readonly IGLBalanceService _glService;
        private readonly ISubledgerBalanceService _subledgerService;
        private readonly IExternalEventRepository _externalEventRepository;
        private readonly IBreakRepository _breakRepository;
        private readonly IRailSyncStateMachine _stateMachine;
        private readonly ILogger<ReconciliationEngine> _logger;

        private const decimal DEFAULT_TOLERANCE = 0.01m;
        private const decimal DEFAULT_PERCENTAGE_TOLERANCE = 0.005m;

        public ReconciliationEngine(
            INostroBalanceService nostroService,
            IGLBalanceService glService,
            ISubledgerBalanceService subledgerService,
            IExternalEventRepository externalEventRepository,
            IBreakRepository breakRepository,
            IRailSyncStateMachine stateMachine,
            ILogger<ReconciliationEngine> logger)
        {
            _nostroService = nostroService;
            _glService = glService;
            _subledgerService = subledgerService;
            _externalEventRepository = externalEventRepository;
            _breakRepository = breakRepository;
            _stateMachine = stateMachine;
            _logger = logger;
        }

        public async Task<ReconciliationResult> ReconcilePaymentAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default)
        {
            var startTime = DateTime.UtcNow;
            var result = new ReconciliationResult
            {
                PaymentId = payment.Id,
                KoreId = payment.KoreId,
                ReconciliationTime = startTime
            };

            _logger.LogDebug("Starting reconciliation for payment {PaymentId} ({KoreId})", payment.Id, payment.KoreId);

            // Run all three reconciliation checks
            var nostroGLTask = ReconcileNostroGLAsync(payment, cancellationToken);
            var glSubledgerTask = ReconcileGLSubledgerAsync(payment, cancellationToken);
            var railLedgerTask = ReconcileRailLedgerAsync(payment, cancellationToken);

            await Task.WhenAll(nostroGLTask, glSubledgerTask, railLedgerTask);

            result.NostroGLResult = await nostroGLTask;
            result.GLSubledgerResult = await glSubledgerTask;
            result.RailLedgerResult = await railLedgerTask;

            // Determine if fully reconciled
            result.IsFullyReconciled = result.NostroGLResult.IsReconciled &&
                                       result.GLSubledgerResult.IsReconciled &&
                                       result.RailLedgerResult.IsReconciled;

            // Detect and create breaks
            result.Breaks = await DetectBreaksAsync(payment, result, cancellationToken);

            // Compute recommended state
            var evidence = new PaymentEvidence
            {
                HasArtifacts = result.RailLedgerResult.HasSourceEvidence,
                HasMatchedPayment = true,
                HasSettlementEvidence = result.RailLedgerResult.IsReconciled,
                HasNostroEvidence = result.NostroGLResult.HasSourceEvidence,
                HasGLEvidence = result.NostroGLResult.HasTargetEvidence,
                HasSubledgerEvidence = result.GLSubledgerResult.HasTargetEvidence,
                HasContradictoryEvidence = result.Breaks.Any(b => b.BreakType == BreakTypes.AMOUNT_VARIANCE),
                HasDispute = result.Breaks.Any(b => b.Severity == BreakSeverity.P0)
            };

            result.RecommendedState = _stateMachine.ComputeConvergentState(evidence);
            result.Duration = DateTime.UtcNow - startTime;

            _logger.LogInformation(
                "Reconciliation complete for payment {PaymentId}: FullyReconciled={IsReconciled}, Breaks={BreakCount}, RecommendedState={State}",
                payment.Id,
                result.IsFullyReconciled,
                result.Breaks.Count,
                result.RecommendedState);

            return result;
        }

        public async Task<ReconciliationCheckResult> ReconcileNostroGLAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default)
        {
            var result = new ReconciliationCheckResult
            {
                CheckType = "NOSTRO_GL"
            };

            try
            {
                // Get Nostro balance/transaction evidence
                var nostroEvidence = await _nostroService.GetTransactionEvidenceAsync(
                    payment.NostroAccountRef,
                    payment.Id,
                    cancellationToken);

                result.HasSourceEvidence = nostroEvidence != null;
                result.SourceAmount = nostroEvidence?.Amount;

                if (nostroEvidence != null)
                {
                    result.EvidenceIds.Add(nostroEvidence.EvidenceId);
                }

                // Get GL posting evidence
                var glEvidence = await _glService.GetPostingEvidenceAsync(
                    payment.GlAccountRef,
                    payment.Id,
                    cancellationToken);

                result.HasTargetEvidence = glEvidence != null;
                result.TargetAmount = glEvidence?.Amount;

                if (glEvidence != null)
                {
                    result.EvidenceIds.Add(glEvidence.EvidenceId);
                }

                // Check reconciliation
                if (result.HasSourceEvidence && result.HasTargetEvidence)
                {
                    result.Variance = result.TargetAmount - result.SourceAmount;
                    result.VarianceWithinTolerance = Math.Abs(result.Variance ?? 0) <= DEFAULT_TOLERANCE;
                    result.IsReconciled = result.VarianceWithinTolerance;

                    if (!result.IsReconciled)
                    {
                        result.BreakType = BreakTypes.NOSTRO_GL;
                        result.BreakReason = $"Nostro/GL variance of {result.Variance:F4} {payment.Currency} exceeds tolerance";
                    }
                }
                else if (result.HasSourceEvidence && !result.HasTargetEvidence)
                {
                    result.BreakType = BreakTypes.MISSING_GL_POSTING;
                    result.BreakReason = "Nostro credit exists but GL posting missing";
                }
                else if (!result.HasSourceEvidence && result.HasTargetEvidence)
                {
                    result.BreakType = BreakTypes.MISSING_NOSTRO_CREDIT;
                    result.BreakReason = "GL posting exists but Nostro credit missing";
                }

                result.Details["nostro_account"] = payment.NostroAccountRef;
                result.Details["gl_account"] = payment.GlAccountRef;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling Nostro/GL for payment {PaymentId}", payment.Id);
                result.BreakType = BreakTypes.NOSTRO_GL;
                result.BreakReason = $"Reconciliation error: {ex.Message}";
            }

            return result;
        }

        public async Task<ReconciliationCheckResult> ReconcileGLSubledgerAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default)
        {
            var result = new ReconciliationCheckResult
            {
                CheckType = "GL_SUBLEDGER"
            };

            try
            {
                // Get GL posting evidence
                var glEvidence = await _glService.GetPostingEvidenceAsync(
                    payment.GlAccountRef,
                    payment.Id,
                    cancellationToken);

                result.HasSourceEvidence = glEvidence != null;
                result.SourceAmount = glEvidence?.Amount;

                if (glEvidence != null)
                {
                    result.EvidenceIds.Add(glEvidence.EvidenceId);
                }

                // Get Sub-ledger posting evidence
                var subledgerEvidence = await _subledgerService.GetPostingEvidenceAsync(
                    payment.SubledgerAccountRef,
                    payment.Id,
                    cancellationToken);

                result.HasTargetEvidence = subledgerEvidence != null;
                result.TargetAmount = subledgerEvidence?.Amount;

                if (subledgerEvidence != null)
                {
                    result.EvidenceIds.Add(subledgerEvidence.EvidenceId);
                }

                // Check reconciliation
                if (result.HasSourceEvidence && result.HasTargetEvidence)
                {
                    result.Variance = result.TargetAmount - result.SourceAmount;
                    result.VarianceWithinTolerance = Math.Abs(result.Variance ?? 0) <= DEFAULT_TOLERANCE;
                    result.IsReconciled = result.VarianceWithinTolerance;

                    if (!result.IsReconciled)
                    {
                        result.BreakType = BreakTypes.GL_SUBLEDGER;
                        result.BreakReason = $"GL/Sub-ledger variance of {result.Variance:F4} {payment.Currency} exceeds tolerance";
                    }
                }
                else if (result.HasSourceEvidence && !result.HasTargetEvidence)
                {
                    result.BreakType = BreakTypes.MISSING_SUBLEDGER_POSTING;
                    result.BreakReason = "GL posting exists but sub-ledger posting missing";
                }

                result.Details["gl_account"] = payment.GlAccountRef;
                result.Details["subledger_account"] = payment.SubledgerAccountRef;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling GL/Sub-ledger for payment {PaymentId}", payment.Id);
                result.BreakType = BreakTypes.GL_SUBLEDGER;
                result.BreakReason = $"Reconciliation error: {ex.Message}";
            }

            return result;
        }

        public async Task<ReconciliationCheckResult> ReconcileRailLedgerAsync(
            CanonicalPaymentEntity payment,
            CancellationToken cancellationToken = default)
        {
            var result = new ReconciliationCheckResult
            {
                CheckType = "RAIL_LEDGER"
            };

            try
            {
                // Get external rail artifacts
                var railArtifacts = await _externalEventRepository.GetByPaymentIdAsync(
                    payment.Id,
                    cancellationToken);

                result.HasSourceEvidence = railArtifacts.Any();
                result.SourceAmount = railArtifacts
                    .Where(a => a.Amount.HasValue)
                    .Sum(a => a.Amount ?? 0);

                foreach (var artifact in railArtifacts)
                {
                    result.EvidenceIds.Add(artifact.Id.ToString());
                }

                // Get ledger evidence (GL + Sub-ledger)
                var glEvidence = await _glService.GetPostingEvidenceAsync(
                    payment.GlAccountRef,
                    payment.Id,
                    cancellationToken);

                result.HasTargetEvidence = glEvidence != null;
                result.TargetAmount = glEvidence?.Amount;

                // Check reconciliation
                if (result.HasSourceEvidence && result.HasTargetEvidence)
                {
                    result.Variance = result.TargetAmount - result.SourceAmount;
                    var percentageVariance = result.SourceAmount > 0
                        ? Math.Abs(result.Variance ?? 0) / result.SourceAmount.Value
                        : 0;

                    result.VarianceWithinTolerance = Math.Abs(result.Variance ?? 0) <= DEFAULT_TOLERANCE ||
                                                    percentageVariance <= DEFAULT_PERCENTAGE_TOLERANCE;
                    result.IsReconciled = result.VarianceWithinTolerance;

                    if (!result.IsReconciled)
                    {
                        result.BreakType = BreakTypes.RAIL_LEDGER;
                        result.BreakReason = $"Rail/Ledger variance of {result.Variance:F4} {payment.Currency} exceeds tolerance";
                    }
                }
                else if (result.HasSourceEvidence && !result.HasTargetEvidence)
                {
                    result.BreakType = BreakTypes.RAIL_LEDGER;
                    result.BreakReason = "Rail artifacts exist but ledger posting missing";
                }
                else if (!result.HasSourceEvidence)
                {
                    result.BreakType = BreakTypes.UNMATCHED_ARTIFACT;
                    result.BreakReason = "No rail artifacts found for payment";
                }

                result.Details["artifact_count"] = railArtifacts.Count;
                result.Details["rail"] = payment.Rail;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling Rail/Ledger for payment {PaymentId}", payment.Id);
                result.BreakType = BreakTypes.RAIL_LEDGER;
                result.BreakReason = $"Reconciliation error: {ex.Message}";
            }

            return result;
        }

        public async Task<BatchReconciliationResult> RunContinuousReconciliationAsync(
            ReconciliationBatchOptions options,
            CancellationToken cancellationToken = default)
        {
            var startTime = DateTime.UtcNow;
            var result = new BatchReconciliationResult();

            _logger.LogInformation("Starting continuous reconciliation batch with size {BatchSize}", options.BatchSize);

            // This would typically query for payments needing reconciliation
            // For now, return empty result as this requires repository implementation
            result.Duration = DateTime.UtcNow - startTime;

            _logger.LogInformation(
                "Continuous reconciliation complete: Processed={Processed}, Reconciled={Reconciled}, Breaks={Breaks}",
                result.TotalProcessed,
                result.FullyReconciled,
                result.BreaksCreated);

            return result;
        }

        public async Task<List<ReconciliationBreakEntity>> DetectBreaksAsync(
            CanonicalPaymentEntity payment,
            ReconciliationResult reconciliationResult,
            CancellationToken cancellationToken = default)
        {
            var breaks = new List<ReconciliationBreakEntity>();
            var now = DateTime.UtcNow;

            // Check Nostro/GL break
            if (!string.IsNullOrEmpty(reconciliationResult.NostroGLResult.BreakType))
            {
                var existingBreak = await _breakRepository.GetOpenBreakAsync(
                    payment.Id,
                    reconciliationResult.NostroGLResult.BreakType,
                    cancellationToken);

                if (existingBreak == null)
                {
                    breaks.Add(CreateBreak(
                        payment,
                        reconciliationResult.NostroGLResult.BreakType,
                        reconciliationResult.NostroGLResult.BreakReason ?? "Nostro/GL reconciliation break",
                        reconciliationResult.NostroGLResult,
                        now));
                }
            }

            // Check GL/Sub-ledger break
            if (!string.IsNullOrEmpty(reconciliationResult.GLSubledgerResult.BreakType))
            {
                var existingBreak = await _breakRepository.GetOpenBreakAsync(
                    payment.Id,
                    reconciliationResult.GLSubledgerResult.BreakType,
                    cancellationToken);

                if (existingBreak == null)
                {
                    breaks.Add(CreateBreak(
                        payment,
                        reconciliationResult.GLSubledgerResult.BreakType,
                        reconciliationResult.GLSubledgerResult.BreakReason ?? "GL/Sub-ledger reconciliation break",
                        reconciliationResult.GLSubledgerResult,
                        now));
                }
            }

            // Check Rail/Ledger break
            if (!string.IsNullOrEmpty(reconciliationResult.RailLedgerResult.BreakType))
            {
                var existingBreak = await _breakRepository.GetOpenBreakAsync(
                    payment.Id,
                    reconciliationResult.RailLedgerResult.BreakType,
                    cancellationToken);

                if (existingBreak == null)
                {
                    breaks.Add(CreateBreak(
                        payment,
                        reconciliationResult.RailLedgerResult.BreakType,
                        reconciliationResult.RailLedgerResult.BreakReason ?? "Rail/Ledger reconciliation break",
                        reconciliationResult.RailLedgerResult,
                        now));
                }
            }

            // Save breaks
            foreach (var breakEntity in breaks)
            {
                await _breakRepository.AddAsync(breakEntity, cancellationToken);
            }

            return breaks;
        }

        private ReconciliationBreakEntity CreateBreak(
            CanonicalPaymentEntity payment,
            string breakType,
            string reason,
            ReconciliationCheckResult checkResult,
            DateTime now)
        {
            var severity = DetermineSeverity(payment, breakType, checkResult);
            var slaHours = BreakSeverity.GetSlaHours(severity);

            return new ReconciliationBreakEntity
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                BreakId = $"BRK-{now:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpper()}",
                BreakType = breakType,
                PaymentId = payment.Id,
                KoreId = payment.KoreId,
                Severity = severity,
                Status = BreakStatus.OPEN,
                OwnerQueue = DetermineOwnerQueue(breakType),
                OpenedAt = now,
                SlaDeadline = now.AddHours(slaHours),
                AgeBucket = AgeBuckets.LESS_THAN_1H,
                Title = $"{breakType}: {payment.KoreId}",
                Description = reason,
                ExpectedAmount = checkResult.SourceAmount,
                ActualAmount = checkResult.TargetAmount,
                AmountVariance = checkResult.Variance,
                Currency = payment.Currency,
                NostroAccountRef = payment.NostroAccountRef,
                GlAccountRef = payment.GlAccountRef,
                SubledgerAccountRef = payment.SubledgerAccountRef,
                EvidenceBundleJson = JsonSerializer.Serialize(new
                {
                    checkType = checkResult.CheckType,
                    evidenceIds = checkResult.EvidenceIds,
                    details = checkResult.Details
                }),
                AuditTrailJson = JsonSerializer.Serialize(new[]
                {
                    new
                    {
                        timestamp = now,
                        action = "CREATED",
                        actor = "SYSTEM",
                        details = reason
                    }
                }),
                CreatedAt = now,
                CreatedBy = "RECONCILIATION_ENGINE"
            };
        }

        private string DetermineSeverity(
            CanonicalPaymentEntity payment,
            string breakType,
            ReconciliationCheckResult checkResult)
        {
            // P0: Large value, regulatory risk, or critical breaks
            if (payment.ExpectedGrossAmount >= 1000000m)
            {
                return BreakSeverity.P0;
            }

            // P1: Medium-large value or amount variance
            if (payment.ExpectedGrossAmount >= 100000m ||
                breakType == BreakTypes.AMOUNT_VARIANCE)
            {
                return BreakSeverity.P1;
            }

            // P2: Standard breaks
            if (breakType == BreakTypes.NOSTRO_GL ||
                breakType == BreakTypes.GL_SUBLEDGER ||
                breakType == BreakTypes.RAIL_LEDGER)
            {
                return BreakSeverity.P2;
            }

            // P3: Low priority
            return BreakSeverity.P3;
        }

        private string DetermineOwnerQueue(string breakType)
        {
            return breakType switch
            {
                BreakTypes.NOSTRO_GL => OwnerQueues.TREASURY,
                BreakTypes.GL_SUBLEDGER => OwnerQueues.FINANCE,
                BreakTypes.RAIL_LEDGER => OwnerQueues.OPS,
                BreakTypes.AMOUNT_VARIANCE => OwnerQueues.OPS,
                BreakTypes.UNMATCHED_ARTIFACT => OwnerQueues.OPS,
                BreakTypes.DUPLICATE_SUSPECT => OwnerQueues.OPS,
                BreakTypes.REVERSAL_MISMATCH => OwnerQueues.TREASURY,
                _ => OwnerQueues.OPS
            };
        }
    }

    /// <summary>Service interfaces for balance/evidence retrieval</summary>
    public interface INostroBalanceService
    {
        Task<TransactionEvidence?> GetTransactionEvidenceAsync(string? accountRef, Guid paymentId, CancellationToken cancellationToken = default);
    }

    public interface IGLBalanceService
    {
        Task<PostingEvidence?> GetPostingEvidenceAsync(string? accountRef, Guid paymentId, CancellationToken cancellationToken = default);
    }

    public interface ISubledgerBalanceService
    {
        Task<PostingEvidence?> GetPostingEvidenceAsync(string? accountRef, Guid paymentId, CancellationToken cancellationToken = default);
    }

    public class TransactionEvidence
    {
        public string EvidenceId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime TransactionDate { get; set; }
        public string? Reference { get; set; }
    }

    public class PostingEvidence
    {
        public string EvidenceId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime PostingDate { get; set; }
        public string? Reference { get; set; }
    }

    /// <summary>Repository interfaces</summary>
    public interface IExternalEventRepository
    {
        Task<ExternalEventEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<List<ExternalEventEntity>> GetByPaymentIdAsync(Guid paymentId, CancellationToken cancellationToken = default);
        Task<List<ExternalEventEntity>> GetUnprocessedAsync(int limit, CancellationToken cancellationToken = default);
        Task AddAsync(ExternalEventEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(ExternalEventEntity entity, CancellationToken cancellationToken = default);
    }

    public interface IBreakRepository
    {
        Task<ReconciliationBreakEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<ReconciliationBreakEntity?> GetOpenBreakAsync(Guid paymentId, string breakType, CancellationToken cancellationToken = default);
        Task<List<ReconciliationBreakEntity>> GetOpenBreaksAsync(BreakQueryOptions options, CancellationToken cancellationToken = default);
        Task AddAsync(ReconciliationBreakEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(ReconciliationBreakEntity entity, CancellationToken cancellationToken = default);
    }

    public class BreakQueryOptions
    {
        public string? Status { get; set; }
        public string? Severity { get; set; }
        public string? OwnerQueue { get; set; }
        public DateTime? OpenedAfter { get; set; }
        public DateTime? SlaDeadlineBefore { get; set; }
        public int Limit { get; set; } = 100;
        public int Offset { get; set; } = 0;
    }
}

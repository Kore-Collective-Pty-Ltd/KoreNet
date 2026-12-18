using System.Text.Json;
using Microsoft.Extensions.Logging;
using Common.Fabric.SettlementTruth;
using RailSync.Module.Entities;
using RailSync.Module.Matching;
using RailSync.Module.Reconciliation;
using System.Security.Cryptography;

namespace RailSync.Module.Services
{
    /// <summary>
    /// Reversal Service - Handles reversal, return, and recall normalization.
    /// Ensures reversals are not netted off until funds recovery evidence exists.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IReversalService
    {
        /// <summary>Process a reversal event</summary>
        Task<ReversalProcessingResult> ProcessReversalEventAsync(
            ExternalEventEntity externalEvent,
            CancellationToken cancellationToken = default);

        /// <summary>Create a reversal record</summary>
        Task<ReversalEntity> CreateReversalAsync(
            CreateReversalRequest request,
            CancellationToken cancellationToken = default);

        /// <summary>Confirm funds recovery</summary>
        Task<ReversalEntity> ConfirmRecoveryAsync(
            Guid reversalId,
            decimal recoveredAmount,
            Guid recoveryEventId,
            object? recoveryEvidence,
            CancellationToken cancellationToken = default);

        /// <summary>Get reversals for a payment</summary>
        Task<List<ReversalEntity>> GetReversalsForPaymentAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default);

        /// <summary>Check for pending reversals without recovery</summary>
        Task<List<ReversalEntity>> GetPendingRecoveriesAsync(
            TimeSpan olderThan,
            CancellationToken cancellationToken = default);

        /// <summary>Normalize reversal type from external event</summary>
        string NormalizeReversalType(ExternalEventEntity externalEvent);

        /// <summary>Determine if reversal can be netted off</summary>
        bool CanNetOffReversal(ReversalEntity reversal);
    }

    /// <summary>Result of reversal processing</summary>
    public class ReversalProcessingResult
    {
        public bool Success { get; set; }
        public ReversalEntity? Reversal { get; set; }
        public CanonicalPaymentEntity? OriginalPayment { get; set; }
        public bool BreakCreated { get; set; }
        public Guid? BreakId { get; set; }
        public string? BreakReason { get; set; }
        public string? Error { get; set; }
    }

    /// <summary>Request to create a reversal</summary>
    public class CreateReversalRequest
    {
        public Guid OriginalPaymentId { get; set; }
        public string OriginalKoreId { get; set; } = string.Empty;
        public string ReversalType { get; set; } = string.Empty;
        public decimal OriginalAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string? ReasonCode { get; set; }
        public Guid? TriggerEventId { get; set; }
        public Guid? ReversalUetr { get; set; }
        public string? ReversalReference { get; set; }
        public string? InitiatingParty { get; set; }
        public Guid? CorrelationId { get; set; }
    }

    /// <summary>Implementation of IReversalService</summary>
    public class ReversalService : IReversalService
    {
        private readonly IReversalRepository _reversalRepository;
        private readonly IPaymentRepository _paymentRepository;
        private readonly IBreakWorkflowService _breakWorkflowService;
        private readonly IMatchingEngine _matchingEngine;
        private readonly ILogger<ReversalService> _logger;

        public ReversalService(
            IReversalRepository reversalRepository,
            IPaymentRepository paymentRepository,
            IBreakWorkflowService breakWorkflowService,
            IMatchingEngine matchingEngine,
            ILogger<ReversalService> logger)
        {
            _reversalRepository = reversalRepository;
            _paymentRepository = paymentRepository;
            _breakWorkflowService = breakWorkflowService;
            _matchingEngine = matchingEngine;
            _logger = logger;
        }

        public async Task<ReversalProcessingResult> ProcessReversalEventAsync(
            ExternalEventEntity externalEvent,
            CancellationToken cancellationToken = default)
        {
            var result = new ReversalProcessingResult();
            string? reversalExecutionId = null;

            // TRUTH CONTROL (PaymentDedupe): reversal-event processing dedupes
            // on the external event id + instruction hash binding event type,
            // source, UETR, amount, currency, reference and correlation — the
            // same reversal event can never create duplicate reversal records
            // across retries, concurrent callers, delayed callbacks or
            // failover. Ambiguous outcomes are marked indeterminate and block
            // resubmission until resolved with evidence.
            var eventHash = RailSyncTruthGuards.InstructionHash(
                $"railsync-reversal-event|{externalEvent.Source}|{externalEvent.EventType}|" +
                $"{externalEvent.Uetr}|{externalEvent.Amount}|{externalEvent.Currency}|" +
                $"{externalEvent.TransactionReference}|{externalEvent.CorrelationId}");
            var eventGate = await RailSyncTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity($"REVERSEL-EVENT-{externalEvent.Id}", eventHash),
                $"RAILSYNC-REV-EVENT-{Guid.NewGuid():N}", "RAILSYNC-MODULE", cancellationToken);
            if (!eventGate.Granted)
            {
                _logger.LogWarning(
                    "Reversal event {EventId} processing blocked by duplicate-execution guard: {Code} — {Detail}",
                    externalEvent.Id, eventGate.Code, eventGate.Detail);
                result.Success = false;
                result.Error = $"Duplicate execution blocked: {eventGate.Code}";
                return result;
            }
            reversalExecutionId = eventGate.ExecutionId!;

            try
            {
                _logger.LogInformation(
                    "Processing reversal event {EventId} of type {EventType}",
                    externalEvent.Id,
                    externalEvent.EventType);

                // Find the original payment
                CanonicalPaymentEntity? originalPayment = null;

                // Try to match by UETR first
                if (externalEvent.Uetr.HasValue)
                {
                    originalPayment = await _paymentRepository.GetByUetrAsync(externalEvent.Uetr.Value, cancellationToken);
                }

                // Try to match by transaction reference
                if (originalPayment == null && !string.IsNullOrEmpty(externalEvent.TransactionReference))
                {
                    // Use matching engine to find candidates
                    var candidates = await _matchingEngine.FindCandidatesAsync(externalEvent, cancellationToken);
                    if (candidates.Count == 1)
                    {
                        originalPayment = candidates[0].Payment;
                    }
                }

                if (originalPayment == null)
                {
                    // Create break for unmatched reversal
                    var breakEntity = await _breakWorkflowService.CreateBreakAsync(new CreateBreakRequest
                    {
                        BreakType = BreakTypes.REVERSAL_MISMATCH,
                        Title = $"Unmatched reversal event: {externalEvent.EventType}",
                        Description = $"Reversal event {externalEvent.Id} could not be matched to an original payment",
                        ExpectedAmount = externalEvent.Amount,
                        Currency = externalEvent.Currency,
                        ExternalEventIds = new List<Guid> { externalEvent.Id },
                        CreatedBy = "REVERSAL_SERVICE"
                    }, cancellationToken);

                    result.BreakCreated = true;
                    result.BreakId = breakEntity.Id;
                    result.BreakReason = "Could not match reversal to original payment";
                    result.Error = "Original payment not found";

                    _logger.LogWarning(
                        "Could not match reversal event {EventId} to original payment, break created: {BreakId}",
                        externalEvent.Id,
                        breakEntity.BreakId);

                    await RailSyncTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                        reversalExecutionId, breakEntity.BreakId.ToString(), cancellationToken);

                    return result;
                }

                result.OriginalPayment = originalPayment;

                // Normalize reversal type
                var reversalType = NormalizeReversalType(externalEvent);

                // Create reversal record
                var reversal = await CreateReversalAsync(new CreateReversalRequest
                {
                    OriginalPaymentId = originalPayment.Id,
                    OriginalKoreId = originalPayment.KoreId,
                    ReversalType = reversalType,
                    OriginalAmount = externalEvent.Amount ?? originalPayment.ExpectedNetAmount,
                    Currency = externalEvent.Currency ?? originalPayment.Currency,
                    Reason = ExtractReversalReason(externalEvent),
                    ReasonCode = ExtractReasonCode(externalEvent),
                    TriggerEventId = externalEvent.Id,
                    ReversalUetr = externalEvent.Uetr,
                    ReversalReference = externalEvent.TransactionReference,
                    CorrelationId = externalEvent.CorrelationId
                }, cancellationToken);

                result.Success = true;
                result.Reversal = reversal;

                // Check if recovery evidence is missing and create break
                if (!reversal.RecoveryConfirmed && reversalType != ReversalTypes.REJECT_PRE_SETTLEMENT)
                {
                    var breakEntity = await _breakWorkflowService.CreateBreakAsync(new CreateBreakRequest
                    {
                        BreakType = BreakTypes.REVERSAL_MISMATCH,
                        PaymentId = originalPayment.Id,
                        KoreId = originalPayment.KoreId,
                        Title = $"Reversal pending recovery: {reversal.ReversalId}",
                        Description = $"Reversal intent exists but recovery proof is missing",
                        ExpectedAmount = reversal.OriginalAmount,
                        Currency = reversal.Currency,
                        ExternalEventIds = new List<Guid> { externalEvent.Id },
                        EvidenceBundle = new
                        {
                            reversal_id = reversal.ReversalId,
                            reversal_type = reversalType,
                            original_payment_id = originalPayment.Id,
                            original_kore_id = originalPayment.KoreId
                        },
                        CreatedBy = "REVERSAL_SERVICE"
                    }, cancellationToken);

                    reversal.BreakId = breakEntity.Id;
                    await _reversalRepository.UpdateAsync(reversal, cancellationToken);

                    result.BreakCreated = true;
                    result.BreakId = breakEntity.Id;
                    result.BreakReason = "Reversal intent exists but recovery proof is missing";

                    _logger.LogInformation(
                        "Break created for reversal {ReversalId} pending recovery: {BreakId}",
                        reversal.ReversalId,
                        breakEntity.BreakId);
                }

                _logger.LogInformation(
                    "Reversal processed: {ReversalId} for payment {PaymentId} ({KoreId}), type: {ReversalType}",
                    reversal.ReversalId,
                    originalPayment.Id,
                    originalPayment.KoreId,
                    reversalType);

                await RailSyncTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                    reversalExecutionId, reversal.ReversalId, cancellationToken);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing reversal event {EventId}", externalEvent.Id);
                result.Error = ex.Message;
                // TRUTH CONTROL: the catch swallows the exception — the
                // outcome may be ambiguous (reversal record may have been
                // persisted before the failure). Mark indeterminate so a
                // resubmission is blocked until resolved with evidence.
                if (reversalExecutionId is not null)
                {
                    await RailSyncTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                        reversalExecutionId, CancellationToken.None);
                }
                return result;
            }
        }

        public async Task<ReversalEntity> CreateReversalAsync(
            CreateReversalRequest request,
            CancellationToken cancellationToken = default)
        {
            // TRUTH CONTROL (PaymentDedupe): reversal creation dedupes on the
            // original payment + reversal type + trigger event + instruction
            // hash — the same reversal can never be recorded twice across
            // retries, concurrent callers, delayed callbacks or failover,
            // including direct callers that bypass ProcessReversalEventAsync.
            var reversalIdentity =
                $"REVERSAL|{request.OriginalPaymentId}|{request.ReversalType}|{request.TriggerEventId}";
            var reversalHash = RailSyncTruthGuards.InstructionHash(
                $"railsync-reversal|{request.OriginalAmount}|{request.Currency}|{request.Reason}|" +
                $"{request.ReasonCode}|{request.ReversalUetr}|{request.ReversalReference}|{request.InitiatingParty}");
            var reversalGate = await RailSyncTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(reversalIdentity, reversalHash),
                $"RAILSYNC-REV-CREATE-{Guid.NewGuid():N}", "RAILSYNC-MODULE", cancellationToken);
            if (!reversalGate.Granted)
            {
                throw new InvalidOperationException(
                    $"[RAILSYNC] Duplicate reversal creation blocked: {reversalGate.Code} — {reversalGate.Detail}");
            }
            var reversalExecutionId = reversalGate.ExecutionId!;

            var now = DateTime.UtcNow;

            var reversal = new ReversalEntity
            {
                Id = Guid.NewGuid(),
                ReversalId = GenerateReversalId(now),
                OriginalPaymentId = request.OriginalPaymentId,
                OriginalKoreId = request.OriginalKoreId,
                ReversalType = request.ReversalType,
                Status = DetermineInitialStatus(request.ReversalType),
                OriginalAmount = request.OriginalAmount,
                Currency = request.Currency,
                Reason = request.Reason,
                ReasonCode = request.ReasonCode,
                RecoveryConfirmed = request.ReversalType == ReversalTypes.REJECT_PRE_SETTLEMENT,
                TriggerEventId = request.TriggerEventId,
                ReversalUetr = request.ReversalUetr,
                ReversalReference = request.ReversalReference,
                InitiatingParty = request.InitiatingParty,
                CorrelationId = request.CorrelationId,
                CreatedAt = now
            };

            // For pre-settlement rejections, mark as recovered immediately
            if (request.ReversalType == ReversalTypes.REJECT_PRE_SETTLEMENT)
            {
                reversal.RecoveryConfirmed = true;
                reversal.RecoveryConfirmedAt = now;
                reversal.RecoveredAmount = request.OriginalAmount;
                reversal.Status = ReversalStatus.RECOVERED;
            }

            await _reversalRepository.AddAsync(reversal, cancellationToken);

            await RailSyncTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                reversalExecutionId, reversal.ReversalId, cancellationToken);

            _logger.LogInformation(
                "Reversal created: {ReversalId} for payment {PaymentId}, type: {ReversalType}",
                reversal.ReversalId,
                request.OriginalPaymentId,
                request.ReversalType);

            return reversal;
        }

        public async Task<ReversalEntity> ConfirmRecoveryAsync(
            Guid reversalId,
            decimal recoveredAmount,
            Guid recoveryEventId,
            object? recoveryEvidence,
            CancellationToken cancellationToken = default)
        {
            var reversal = await _reversalRepository.GetByIdAsync(reversalId, cancellationToken);
            if (reversal == null)
            {
                throw new InvalidOperationException($"Reversal not found: {reversalId}");
            }

            // TRUTH CONTROL: marking a reversal RECOVERED is a
            // settlement-state claim — it requires a durable
            // internal-outcome decision backed by the recovery evidence.
            // Absent, conflicting or ambiguous authority fails closed.
            var recoveryVerdict = await RailSyncTruthGuards.AuthorizeRecoveredClaimAsync(
                reversal.ReversalId, recoveryEventId.ToString(), cancellationToken);
            if (!recoveryVerdict.Allowed)
            {
                _logger.LogWarning(
                    "Recovery confirmation denied for reversal {ReversalId} by settlement-truth guard: {Code} — {Detail}",
                    reversal.ReversalId, recoveryVerdict.Code, recoveryVerdict.Detail);
                throw new InvalidOperationException(
                    $"[RAILSYNC] Recovery confirmation denied by settlement-truth guard: {recoveryVerdict.Code} — {recoveryVerdict.Detail}");
            }

            var now = DateTime.UtcNow;

            reversal.RecoveryConfirmed = true;
            reversal.RecoveryConfirmedAt = now;
            reversal.RecoveredAmount = recoveredAmount;
            reversal.RecoveryEventId = recoveryEventId;
            reversal.RecoveryEvidenceJson = recoveryEvidence != null
                ? JsonSerializer.Serialize(recoveryEvidence)
                : null;
            reversal.UpdatedAt = now;

            // Determine final status based on recovered amount
            if (recoveredAmount >= reversal.OriginalAmount)
            {
                reversal.Status = ReversalStatus.RECOVERED;
            }
            else if (recoveredAmount > 0)
            {
                reversal.Status = ReversalStatus.PARTIALLY_RECOVERED;
            }
            else
            {
                reversal.Status = ReversalStatus.RECOVERY_FAILED;
            }

            await _reversalRepository.UpdateAsync(reversal, cancellationToken);

            _logger.LogInformation(
                "Recovery confirmed for reversal {ReversalId}: {RecoveredAmount} {Currency} (original: {OriginalAmount})",
                reversal.ReversalId,
                recoveredAmount,
                reversal.Currency,
                reversal.OriginalAmount);

            return reversal;
        }

        public async Task<List<ReversalEntity>> GetReversalsForPaymentAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default)
        {
            return await _reversalRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
        }

        public async Task<List<ReversalEntity>> GetPendingRecoveriesAsync(
            TimeSpan olderThan,
            CancellationToken cancellationToken = default)
        {
            var cutoff = DateTime.UtcNow - olderThan;
            return await _reversalRepository.GetPendingRecoveriesAsync(cutoff, cancellationToken);
        }

        public string NormalizeReversalType(ExternalEventEntity externalEvent)
        {
            var eventType = externalEvent.EventType.ToUpperInvariant();
            var source = externalEvent.Source.ToUpperInvariant();

            // SWIFT message types
            if (source == "SWIFT" || source.Contains("SWIFT"))
            {
                if (eventType.Contains("NAK") || eventType.Contains("REJECT"))
                {
                    return ReversalTypes.REJECT_PRE_SETTLEMENT;
                }

                if (eventType.Contains("RETURN") || eventType == "PACS_004" || eventType == "MT196")
                {
                    return ReversalTypes.RETURN_POST_SETTLEMENT;
                }

                if (eventType.Contains("RECALL") || eventType == "CAMT_056")
                {
                    return ReversalTypes.RECALL_REQUESTED;
                }
            }

            // Check reason codes in payload
            var reasonCode = ExtractReasonCode(externalEvent);
            if (!string.IsNullOrEmpty(reasonCode))
            {
                // Pre-settlement rejection codes
                if (reasonCode == ReversalReasonCodes.AC01 ||
                    reasonCode == ReversalReasonCodes.AC04 ||
                    reasonCode == ReversalReasonCodes.AC06 ||
                    reasonCode == ReversalReasonCodes.RC01)
                {
                    return ReversalTypes.REJECT_PRE_SETTLEMENT;
                }

                // Return codes
                if (reasonCode == ReversalReasonCodes.CUST ||
                    reasonCode == ReversalReasonCodes.AM09 ||
                    reasonCode == ReversalReasonCodes.BE01)
                {
                    return ReversalTypes.RETURN_POST_SETTLEMENT;
                }

                // Fraud/duplicate
                if (reasonCode == ReversalReasonCodes.FRAD ||
                    reasonCode == ReversalReasonCodes.DUPL ||
                    reasonCode == ReversalReasonCodes.AM05)
                {
                    return ReversalTypes.RECALL_REQUESTED;
                }
            }

            // Default based on event type keywords
            if (eventType.Contains("REJECT") || eventType.Contains("NAK"))
            {
                return ReversalTypes.REJECT_PRE_SETTLEMENT;
            }

            if (eventType.Contains("RETURN"))
            {
                return ReversalTypes.RETURN_POST_SETTLEMENT;
            }

            if (eventType.Contains("RECALL") || eventType.Contains("CANCEL"))
            {
                return ReversalTypes.RECALL_REQUESTED;
            }

            if (eventType.Contains("CHARGEBACK"))
            {
                return ReversalTypes.CHARGEBACK;
            }

            // Default to return post-settlement
            return ReversalTypes.RETURN_POST_SETTLEMENT;
        }

        public bool CanNetOffReversal(ReversalEntity reversal)
        {
            // Rule: Do not net off reversals until funds recovery evidence exists
            if (!reversal.RecoveryConfirmed)
            {
                return false;
            }

            // Pre-settlement rejections can be netted immediately (funds never left)
            if (reversal.ReversalType == ReversalTypes.REJECT_PRE_SETTLEMENT)
            {
                return true;
            }

            // Post-settlement returns require recovery confirmation
            if (reversal.ReversalType == ReversalTypes.RETURN_POST_SETTLEMENT ||
                reversal.ReversalType == ReversalTypes.FUNDS_RECOVERED)
            {
                return reversal.RecoveryConfirmed && reversal.RecoveredAmount > 0;
            }

            // Recalls require full recovery
            if (reversal.ReversalType == ReversalTypes.RECALL_REQUESTED)
            {
                return reversal.RecoveryConfirmed &&
                       reversal.RecoveredAmount >= reversal.OriginalAmount;
            }

            return false;
        }

        private static string GenerateReversalId(DateTime timestamp)
        {
            return $"REV-{timestamp:yyyyMMdd}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
        }

        private static string DetermineInitialStatus(string reversalType)
        {
            return reversalType switch
            {
                ReversalTypes.REJECT_PRE_SETTLEMENT => ReversalStatus.RECOVERED,
                ReversalTypes.RETURN_POST_SETTLEMENT => ReversalStatus.PENDING_RECOVERY,
                ReversalTypes.RECALL_REQUESTED => ReversalStatus.INITIATED,
                ReversalTypes.FUNDS_RECOVERED => ReversalStatus.RECOVERED,
                _ => ReversalStatus.INITIATED
            };
        }

        private static string ExtractReversalReason(ExternalEventEntity externalEvent)
        {
            if (!string.IsNullOrEmpty(externalEvent.NormalizedPayload))
            {
                try
                {
                    var payload = JsonSerializer.Deserialize<Dictionary<string, object>>(externalEvent.NormalizedPayload);
                    if (payload != null)
                    {
                        if (payload.TryGetValue("reason", out var reason))
                        {
                            return reason?.ToString() ?? "Unknown reason";
                        }
                        if (payload.TryGetValue("rejection_reason", out var rejectionReason))
                        {
                            return rejectionReason?.ToString() ?? "Unknown reason";
                        }
                        if (payload.TryGetValue("return_reason", out var returnReason))
                        {
                            return returnReason?.ToString() ?? "Unknown reason";
                        }
                    }
                }
                catch
                {
                    // Ignore parsing errors
                }
            }

            return $"Reversal from {externalEvent.Source}: {externalEvent.EventType}";
        }

        private static string? ExtractReasonCode(ExternalEventEntity externalEvent)
        {
            if (!string.IsNullOrEmpty(externalEvent.NormalizedPayload))
            {
                try
                {
                    var payload = JsonSerializer.Deserialize<Dictionary<string, object>>(externalEvent.NormalizedPayload);
                    if (payload != null)
                    {
                        if (payload.TryGetValue("reason_code", out var reasonCode))
                        {
                            return reasonCode?.ToString();
                        }
                        if (payload.TryGetValue("rejection_code", out var rejectionCode))
                        {
                            return rejectionCode?.ToString();
                        }
                        if (payload.TryGetValue("return_code", out var returnCode))
                        {
                            return returnCode?.ToString();
                        }
                    }
                }
                catch
                {
                    // Ignore parsing errors
                }
            }

            return null;
        }
    }

    /// <summary>Repository interface for ReversalEntity</summary>
    public interface IReversalRepository
    {
        Task<ReversalEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<List<ReversalEntity>> GetByPaymentIdAsync(Guid paymentId, CancellationToken cancellationToken = default);
        Task<List<ReversalEntity>> GetPendingRecoveriesAsync(DateTime olderThan, CancellationToken cancellationToken = default);
        Task AddAsync(ReversalEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(ReversalEntity entity, CancellationToken cancellationToken = default);
    }
}

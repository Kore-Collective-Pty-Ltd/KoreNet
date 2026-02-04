using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.Services.TreasuryForcedConvergence
{
    /// <summary>
    /// LEDGER STATE MACHINE SERVICE
    /// Version: 7.7.7
    /// 
    /// Implements the canonical state machine for Treasury Forced Convergence:
    /// INITIATED -> ACKNOWLEDGED -> SETTLED -> POSTED -> AVAILABLE -> SPENDABLE
    /// 
    /// Each transition is:
    /// - Timestamped
    /// - LICK-signed
    /// - Traceable (KoreID + UETR/IMAD/OMAD)
    /// 
    /// Detects and records state divergence. Throws LedgerStateMismatchException when:
    /// - SETTLED -> POSTED exceeds SLA (configurable per bank)
    /// - POSTED true but AVAILABLE or SPENDABLE false
    /// </summary>
    public interface ILedgerStateMachineService
    {
        Task<LedgerStateTransitionResult> InitiateTransactionAsync(
            LedgerStateInitiateRequest request,
            CancellationToken ct = default);

        Task<LedgerStateTransitionResult> TransitionStateAsync(
            string koreId,
            LedgerState targetState,
            LedgerStateTransitionContext context,
            CancellationToken ct = default);

        Task<LedgerStateRecord> GetStateRecordAsync(
            string koreId,
            CancellationToken ct = default);

        Task<LedgerStateRecord> GetStateRecordByUetrAsync(
            Guid uetr,
            CancellationToken ct = default);

        Task<List<LedgerStateRecord>> GetDivergentRecordsAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<LedgerStateRecord>> GetSlaBreachedRecordsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<LedgerStateDivergenceResult> CheckDivergenceAsync(
            string koreId,
            CancellationToken ct = default);

        Task<LedgerStateAuditResult> GetAuditTrailAsync(
            string koreId,
            CancellationToken ct = default);

        Task<BankSlaConfiguration> GetBankSlaConfigurationAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<LedgerStateBatchResult> ProcessBatchTransitionsAsync(
            List<LedgerStateBatchRequest> requests,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Canonical ledger states for Treasury Forced Convergence
    /// </summary>
    public enum LedgerState
    {
        INITIATED = 0,
        ACKNOWLEDGED = 1,
        SETTLED = 2,
        POSTED = 3,
        AVAILABLE = 4,
        SPENDABLE = 5
    }

    /// <summary>
    /// Exception thrown when ledger state divergence is detected
    /// </summary>
    public class LedgerStateMismatchException : Exception
    {
        public string KoreId { get; }
        public Guid? Uetr { get; }
        public string BankSwift { get; }
        public LedgerState ExpectedState { get; }
        public LedgerState ActualState { get; }
        public string DivergenceType { get; }
        public TimeSpan? SlaExceededBy { get; }
        public DateTime DetectedAt { get; }
        public string DivergenceClassification { get; }

        public LedgerStateMismatchException(
            string koreId,
            Guid? uetr,
            string bankSwift,
            LedgerState expectedState,
            LedgerState actualState,
            string divergenceType,
            TimeSpan? slaExceededBy = null,
            string? divergenceClassification = null)
            : base($"Ledger state mismatch for KoreId {koreId}: Expected {expectedState}, Actual {actualState}. Type: {divergenceType}")
        {
            KoreId = koreId;
            Uetr = uetr;
            BankSwift = bankSwift;
            ExpectedState = expectedState;
            ActualState = actualState;
            DivergenceType = divergenceType;
            SlaExceededBy = slaExceededBy;
            DetectedAt = DateTime.UtcNow;
            DivergenceClassification = divergenceClassification ?? "UNCLASSIFIED";
        }
    }

    public class LedgerStateMachineService : ILedgerStateMachineService
    {
        private readonly ILogger<LedgerStateMachineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;

        private static readonly ConcurrentDictionary<string, LedgerStateRecord> _statesByKoreId = new();
        private static readonly ConcurrentDictionary<Guid, LedgerStateRecord> _statesByUetr = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT = "sovereign";

        private static readonly Dictionary<string, BankSlaConfiguration> _bankSlaConfigs = new()
        {
            // FNB (ZA) - Aggressive SLA, T+6h early escalation
            { "FIABORNJXXX", new BankSlaConfiguration
            {
                BankSwift = "FIABORNJXXX",
                BankName = "First National Bank (FNB)",
                Country = "ZA",
                SlaProfile = "AGGRESSIVE",
                SettledToPostedSlaHours = 6,
                PostedToAvailableSlaHours = 2,
                AvailableToSpendableSlaHours = 1,
                EarlyEscalationHours = 6,
                DivergenceClassification = "HOGAN_SOFT_LOCK_SUSPENSE_TRAP",
                DossierEmphasis = "SARB_FSCA_PACK",
                PreferredExitRoutes = new[] { "RTGS_ABSA", "RTGS_STANDARD", "RTGS_OTHER_TREASURY" }
            }},
            // ABSA (ZA) - Medium SLA, T+24h compliance memo
            { "ABSABORNJXXX", new BankSlaConfiguration
            {
                BankSwift = "ABSABORNJXXX",
                BankName = "ABSA Bank",
                Country = "ZA",
                SlaProfile = "MEDIUM",
                SettledToPostedSlaHours = 24,
                PostedToAvailableSlaHours = 6,
                AvailableToSpendableSlaHours = 2,
                EarlyEscalationHours = 24,
                DivergenceClassification = "COMPLIANCE_LATENCY_PATTERN",
                DossierEmphasis = "NOSTRO_VOSTRO_COMPLIANCE_TRAIL",
                PreferredExitRoutes = new[] { "RTGS", "TREASURY_TO_TREASURY" }
            }},
            // Capitec (ZA) - Very aggressive SLA, T+2h ops + withdrawal readiness
            { "CABORNJXXX", new BankSlaConfiguration
            {
                BankSwift = "CABORNJXXX",
                BankName = "Capitec Bank",
                Country = "ZA",
                SlaProfile = "VERY_AGGRESSIVE",
                SettledToPostedSlaHours = 2,
                PostedToAvailableSlaHours = 1,
                AvailableToSpendableSlaHours = 0.5,
                EarlyEscalationHours = 2,
                DivergenceClassification = "RETAIL_MASKING_VISIBILITY_DELAY",
                DossierEmphasis = "POSTING_VS_CHANNEL_VISIBILITY_MISMATCH",
                PreferredExitRoutes = new[] { "RTGS_IMMEDIATE" }
            }},
            // Deutsche (DE) - Medium-high SLA, T+24h treasury ops escalation
            { "DEUTDEFFXXX", new BankSlaConfiguration
            {
                BankSwift = "DEUTDEFFXXX",
                BankName = "Deutsche Bank",
                Country = "DE",
                SlaProfile = "MEDIUM_HIGH",
                SettledToPostedSlaHours = 24,
                PostedToAvailableSlaHours = 12,
                AvailableToSpendableSlaHours = 4,
                EarlyEscalationHours = 24,
                DivergenceClassification = "TARGET2_CLEAN_VISIBILITY_LAG",
                DossierEmphasis = "TARGET2_PROOF_INTERNAL_POSTING_SLA",
                PreferredExitRoutes = new[] { "ABN_ECB_CORRIDOR", "TARGET2" }
            }},
            // ABN AMRO (NL) - Higher tolerance, T+24h internal escalation
            { "ABNANL2AXXX", new BankSlaConfiguration
            {
                BankSwift = "ABNANL2AXXX",
                BankName = "ABN AMRO Bank",
                Country = "NL",
                SlaProfile = "HIGHER_TOLERANCE",
                SettledToPostedSlaHours = 36,
                PostedToAvailableSlaHours = 12,
                AvailableToSpendableSlaHours = 6,
                EarlyEscalationHours = 24,
                DivergenceClassification = "MANAGEMENT_APPROVAL_DRAG",
                DossierEmphasis = "TREASURY_CONFIRMATION_OPS_QUEUE",
                PreferredExitRoutes = new[] { "DEUTSCHE_ECB_TARGET2", "TARGET2" }
            }},
            // JPM (US) - Medium SLA, T+6h treasury escalation
            { "CHABORNJXXX", new BankSlaConfiguration
            {
                BankSwift = "CHABORNJXXX",
                BankName = "JPMorgan Chase",
                Country = "US",
                SlaProfile = "MEDIUM",
                SettledToPostedSlaHours = 12,
                PostedToAvailableSlaHours = 6,
                AvailableToSpendableSlaHours = 2,
                EarlyEscalationHours = 6,
                DivergenceClassification = "DIRECTION_CHANNELS_OPS_GATING",
                DossierEmphasis = "FEDWIRE_IMAD_OMAD_ENFORCEMENT",
                PreferredExitRoutes = new[] { "CITI_FEDWIRE", "BNY_FEDWIRE" }
            }},
            // Citi (US) - Medium SLA, T+24h legal+compliance readiness
            { "CITIUS33XXX", new BankSlaConfiguration
            {
                BankSwift = "CITIUS33XXX",
                BankName = "Citibank",
                Country = "US",
                SlaProfile = "MEDIUM",
                SettledToPostedSlaHours = 24,
                PostedToAvailableSlaHours = 12,
                AvailableToSpendableSlaHours = 4,
                EarlyEscalationHours = 24,
                DivergenceClassification = "TRUST_IOLTA_LIMBO_RISK",
                DossierEmphasis = "TRUST_ACCOUNTING_EXPOSURE_POSTING_DUTY",
                PreferredExitRoutes = new[] { "JPM_FEDWIRE_DIRECT" }
            }}
        };

        private static readonly BankSlaConfiguration _defaultSlaConfig = new()
        {
            BankSwift = "DEFAULT",
            BankName = "Default Configuration",
            Country = "XX",
            SlaProfile = "STANDARD",
            SettledToPostedSlaHours = 24,
            PostedToAvailableSlaHours = 12,
            AvailableToSpendableSlaHours = 6,
            EarlyEscalationHours = 24,
            DivergenceClassification = "STANDARD_DIVERGENCE",
            DossierEmphasis = "STANDARD_PACK",
            PreferredExitRoutes = new[] { "RTGS", "SWIFT" }
        };

        public LedgerStateMachineService(
            ILogger<LedgerStateMachineService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
        }

        public async Task<LedgerStateTransitionResult> InitiateTransactionAsync(
            LedgerStateInitiateRequest request,
            CancellationToken ct = default)
        {
            var result = new LedgerStateTransitionResult
            {
                KoreId = request.KoreId,
                TransitionedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_STATE_MACHINE: Initiating transaction for KoreId {KoreId}",
                    request.KoreId);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another operation is in progress for this KoreId";
                    return result;
                }

                try
                {
                    if (_statesByKoreId.ContainsKey(request.KoreId))
                    {
                        result.ErrorCode = "ALREADY_EXISTS";
                        result.ErrorMessage = $"Transaction {request.KoreId} already exists";
                        return result;
                    }

                    var bankConfig = GetBankSlaConfigurationInternal(request.BankSwift);
                    var now = DateTime.UtcNow;

                    var lickSignature = await GenerateLickSignatureAsync(request.KoreId, LedgerState.INITIATED, now, ct);

                    var stateRecord = new LedgerStateRecord
                    {
                        Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        Imad = request.Imad,
                        Omad = request.Omad,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        CurrentState = LedgerState.INITIATED,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        BeneficiaryAccount = request.BeneficiaryAccount,
                        BeneficiaryName = request.BeneficiaryName,
                        OriginatorAccount = request.OriginatorAccount,
                        OriginatorName = request.OriginatorName,
                        SettlementSystem = request.SettlementSystem,
                        SlaProfile = bankConfig.SlaProfile,
                        InitiatedAt = now,
                        InitiatedLickSignature = lickSignature,
                        SettledToPostedSlaDeadline = null,
                        PostedToAvailableSlaDeadline = null,
                        AvailableToSpendableSlaDeadline = null,
                        IsDivergent = false,
                        DivergenceType = null,
                        DivergenceClassification = null,
                        CreatedAt = now,
                        CreatedBy = request.InitiatedBy ?? "system",
                        StateHistory = new List<LedgerStateHistoryEntry>
                        {
                            new()
                            {
                                State = LedgerState.INITIATED,
                                Timestamp = now,
                                LickSignature = lickSignature,
                                Actor = request.InitiatedBy ?? "system"
                            }
                        }
                    };

                    _statesByKoreId[request.KoreId] = stateRecord;
                    if (stateRecord.Uetr.HasValue)
                    {
                        _statesByUetr[stateRecord.Uetr.Value] = stateRecord;
                    }

                    await _auditTrail.LogAsync("LedgerStateMachine.Initiated", new
                    {
                        stateRecord.Id,
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        stateRecord.Amount,
                        stateRecord.Currency,
                        stateRecord.CurrentState,
                        stateRecord.SlaProfile,
                        lickSignature
                    });

                    await _messageBus.PublishAsync("ledger-state-events", new
                    {
                        EventType = "LEDGER_STATE_INITIATED",
                        stateRecord.Id,
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        stateRecord.Amount,
                        stateRecord.Currency,
                        State = stateRecord.CurrentState.ToString(),
                        Timestamp = now
                    });

                    result.Success = true;
                    result.StateRecord = stateRecord;
                    result.PreviousState = null;
                    result.NewState = LedgerState.INITIATED;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "LEDGER_STATE_MACHINE: Transaction {KoreId} initiated successfully. State: {State}",
                        request.KoreId, LedgerState.INITIATED);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "LEDGER_STATE_MACHINE: Failed to initiate transaction {KoreId}",
                    request.KoreId);

                result.ErrorCode = "INITIATION_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("LedgerStateMachine.InitiationFailed", new
                {
                    request.KoreId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<LedgerStateTransitionResult> TransitionStateAsync(
            string koreId,
            LedgerState targetState,
            LedgerStateTransitionContext context,
            CancellationToken ct = default)
        {
            var result = new LedgerStateTransitionResult
            {
                KoreId = koreId,
                TransitionedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "LEDGER_STATE_MACHINE: Transitioning {KoreId} to state {TargetState}",
                    koreId, targetState);

                var processingLock = _processingLocks.GetOrAdd(koreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another operation is in progress for this KoreId";
                    return result;
                }

                try
                {
                    if (!_statesByKoreId.TryGetValue(koreId, out var stateRecord))
                    {
                        result.ErrorCode = "NOT_FOUND";
                        result.ErrorMessage = $"Transaction {koreId} not found";
                        return result;
                    }

                    var previousState = stateRecord.CurrentState;

                    if (!IsValidTransition(previousState, targetState))
                    {
                        result.ErrorCode = "INVALID_TRANSITION";
                        result.ErrorMessage = $"Invalid transition from {previousState} to {targetState}";
                        return result;
                    }

                    var now = DateTime.UtcNow;
                    var bankConfig = GetBankSlaConfigurationInternal(stateRecord.BankSwift);

                    await CheckAndThrowDivergenceAsync(stateRecord, targetState, bankConfig, now);

                    var lickSignature = await GenerateLickSignatureAsync(koreId, targetState, now, ct);

                    stateRecord.CurrentState = targetState;
                    stateRecord.UpdatedAt = now;
                    stateRecord.UpdatedBy = context.Actor ?? "system";

                    switch (targetState)
                    {
                        case LedgerState.ACKNOWLEDGED:
                            stateRecord.AcknowledgedAt = now;
                            stateRecord.AcknowledgedLickSignature = lickSignature;
                            stateRecord.AckReference = context.Reference;
                            break;

                        case LedgerState.SETTLED:
                            stateRecord.SettledAt = now;
                            stateRecord.SettledLickSignature = lickSignature;
                            stateRecord.SettlementReference = context.Reference;
                            stateRecord.SettledToPostedSlaDeadline = now.AddHours(bankConfig.SettledToPostedSlaHours);
                            break;

                        case LedgerState.POSTED:
                            stateRecord.PostedAt = now;
                            stateRecord.PostedLickSignature = lickSignature;
                            stateRecord.PostingReference = context.Reference;
                            stateRecord.PostedToAvailableSlaDeadline = now.AddHours(bankConfig.PostedToAvailableSlaHours);
                            break;

                        case LedgerState.AVAILABLE:
                            stateRecord.AvailableAt = now;
                            stateRecord.AvailableLickSignature = lickSignature;
                            stateRecord.AvailableToSpendableSlaDeadline = now.AddHours(bankConfig.AvailableToSpendableSlaHours);
                            break;

                        case LedgerState.SPENDABLE:
                            stateRecord.SpendableAt = now;
                            stateRecord.SpendableLickSignature = lickSignature;
                            stateRecord.IsComplete = true;
                            break;
                    }

                    stateRecord.StateHistory.Add(new LedgerStateHistoryEntry
                    {
                        State = targetState,
                        Timestamp = now,
                        LickSignature = lickSignature,
                        Actor = context.Actor ?? "system",
                        Reference = context.Reference,
                        Notes = context.Notes
                    });

                    await _auditTrail.LogAsync("LedgerStateMachine.StateTransitioned", new
                    {
                        stateRecord.Id,
                        stateRecord.KoreId,
                        PreviousState = previousState.ToString(),
                        NewState = targetState.ToString(),
                        stateRecord.BankSwift,
                        lickSignature,
                        context.Reference,
                        Timestamp = now
                    });

                    await _messageBus.PublishAsync("ledger-state-events", new
                    {
                        EventType = "LEDGER_STATE_TRANSITIONED",
                        stateRecord.Id,
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        PreviousState = previousState.ToString(),
                        NewState = targetState.ToString(),
                        Timestamp = now
                    });

                    result.Success = true;
                    result.StateRecord = stateRecord;
                    result.PreviousState = previousState;
                    result.NewState = targetState;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "LEDGER_STATE_MACHINE: Transaction {KoreId} transitioned from {PreviousState} to {NewState}",
                        koreId, previousState, targetState);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (LedgerStateMismatchException ex)
            {
                _logger.LogWarning(
                    "LEDGER_STATE_MACHINE: Divergence detected for {KoreId}: {Message}",
                    koreId, ex.Message);

                result.ErrorCode = "DIVERGENCE_DETECTED";
                result.ErrorMessage = ex.Message;
                result.DivergenceException = ex;

                await _messageBus.PublishAsync("ledger-divergence-events", new
                {
                    EventType = "LEDGER_DIVERGENCE_DETECTED",
                    ex.KoreId,
                    ex.Uetr,
                    ex.BankSwift,
                    ExpectedState = ex.ExpectedState.ToString(),
                    ActualState = ex.ActualState.ToString(),
                    ex.DivergenceType,
                    ex.DivergenceClassification,
                    SlaExceededByMinutes = ex.SlaExceededBy?.TotalMinutes,
                    ex.DetectedAt
                });

                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "LEDGER_STATE_MACHINE: Failed to transition {KoreId} to {TargetState}",
                    koreId, targetState);

                result.ErrorCode = "TRANSITION_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("LedgerStateMachine.TransitionFailed", new
                {
                    koreId,
                    targetState = targetState.ToString(),
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<LedgerStateRecord> GetStateRecordAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _statesByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<LedgerStateRecord> GetStateRecordByUetrAsync(
            Guid uetr,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _statesByUetr.TryGetValue(uetr, out var record);
            return record;
        }

        public async Task<List<LedgerStateRecord>> GetDivergentRecordsAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _statesByKoreId.Values.Where(r => r.IsDivergent);

            if (!string.IsNullOrEmpty(bankSwift))
            {
                query = query.Where(r => r.BankSwift == bankSwift);
            }

            return query
                .OrderBy(r => r.DivergenceDetectedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<List<LedgerStateRecord>> GetSlaBreachedRecordsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            var now = DateTime.UtcNow;

            return _statesByKoreId.Values
                .Where(r => !r.IsComplete && (
                    (r.CurrentState == LedgerState.SETTLED && r.SettledToPostedSlaDeadline.HasValue && now > r.SettledToPostedSlaDeadline.Value) ||
                    (r.CurrentState == LedgerState.POSTED && r.PostedToAvailableSlaDeadline.HasValue && now > r.PostedToAvailableSlaDeadline.Value) ||
                    (r.CurrentState == LedgerState.AVAILABLE && r.AvailableToSpendableSlaDeadline.HasValue && now > r.AvailableToSpendableSlaDeadline.Value)
                ))
                .OrderBy(r => r.SettledToPostedSlaDeadline ?? r.PostedToAvailableSlaDeadline ?? r.AvailableToSpendableSlaDeadline)
                .Take(limit)
                .ToList();
        }

        public async Task<LedgerStateDivergenceResult> CheckDivergenceAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new LedgerStateDivergenceResult
            {
                KoreId = koreId,
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                if (!_statesByKoreId.TryGetValue(koreId, out var stateRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {koreId} not found";
                    return result;
                }

                var now = DateTime.UtcNow;
                var bankConfig = GetBankSlaConfigurationInternal(stateRecord.BankSwift);

                result.CurrentState = stateRecord.CurrentState;
                result.BankSwift = stateRecord.BankSwift;
                result.SlaProfile = stateRecord.SlaProfile;

                if (stateRecord.CurrentState == LedgerState.SETTLED && stateRecord.SettledToPostedSlaDeadline.HasValue)
                {
                    if (now > stateRecord.SettledToPostedSlaDeadline.Value)
                    {
                        result.IsDivergent = true;
                        result.DivergenceType = "SETTLED_TO_POSTED_SLA_BREACH";
                        result.SlaExceededBy = now - stateRecord.SettledToPostedSlaDeadline.Value;
                        result.DivergenceClassification = bankConfig.DivergenceClassification;
                        result.RecommendedAction = "ESCALATE_TO_OPS";
                    }
                }
                else if (stateRecord.CurrentState == LedgerState.POSTED)
                {
                    if (stateRecord.PostedToAvailableSlaDeadline.HasValue && now > stateRecord.PostedToAvailableSlaDeadline.Value)
                    {
                        result.IsDivergent = true;
                        result.DivergenceType = "POSTED_TO_AVAILABLE_SLA_BREACH";
                        result.SlaExceededBy = now - stateRecord.PostedToAvailableSlaDeadline.Value;
                        result.DivergenceClassification = bankConfig.DivergenceClassification;
                        result.RecommendedAction = "ESCALATE_TO_TREASURY";
                    }
                }
                else if (stateRecord.CurrentState == LedgerState.AVAILABLE)
                {
                    if (stateRecord.AvailableToSpendableSlaDeadline.HasValue && now > stateRecord.AvailableToSpendableSlaDeadline.Value)
                    {
                        result.IsDivergent = true;
                        result.DivergenceType = "AVAILABLE_TO_SPENDABLE_SLA_BREACH";
                        result.SlaExceededBy = now - stateRecord.AvailableToSpendableSlaDeadline.Value;
                        result.DivergenceClassification = bankConfig.DivergenceClassification;
                        result.RecommendedAction = "ESCALATE_TO_COMPLIANCE";
                    }
                }

                if (result.IsDivergent && !stateRecord.IsDivergent)
                {
                    stateRecord.IsDivergent = true;
                    stateRecord.DivergenceType = result.DivergenceType;
                    stateRecord.DivergenceClassification = result.DivergenceClassification;
                    stateRecord.DivergenceDetectedAt = now;
                    stateRecord.UpdatedAt = now;

                    await _messageBus.PublishAsync("ledger-divergence-events", new
                    {
                        EventType = "LEDGER_DIVERGENCE_DETECTED",
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        CurrentState = stateRecord.CurrentState.ToString(),
                        result.DivergenceType,
                        result.DivergenceClassification,
                        SlaExceededByMinutes = result.SlaExceededBy?.TotalMinutes,
                        DetectedAt = now
                    });
                }

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "LEDGER_STATE_MACHINE: Failed to check divergence for {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "CHECK_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LedgerStateAuditResult> GetAuditTrailAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new LedgerStateAuditResult
            {
                KoreId = koreId,
                RetrievedAt = DateTime.UtcNow
            };

            try
            {
                if (!_statesByKoreId.TryGetValue(koreId, out var stateRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {koreId} not found";
                    return result;
                }

                result.Success = true;
                result.StateRecord = stateRecord;
                result.StateHistory = stateRecord.StateHistory;
                result.TotalTransitions = stateRecord.StateHistory.Count;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "LEDGER_STATE_MACHINE: Failed to get audit trail for {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "AUDIT_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankSlaConfiguration> GetBankSlaConfigurationAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return GetBankSlaConfigurationInternal(bankSwift);
        }

        public async Task<LedgerStateBatchResult> ProcessBatchTransitionsAsync(
            List<LedgerStateBatchRequest> requests,
            CancellationToken ct = default)
        {
            var result = new LedgerStateBatchResult
            {
                ProcessedAt = DateTime.UtcNow,
                TotalRequests = requests.Count
            };

            var results = new List<LedgerStateTransitionResult>();

            foreach (var request in requests)
            {
                try
                {
                    var transitionResult = await TransitionStateAsync(
                        request.KoreId,
                        request.TargetState,
                        request.Context,
                        ct);

                    results.Add(transitionResult);

                    if (transitionResult.Success)
                    {
                        result.SuccessCount++;
                    }
                    else
                    {
                        result.FailureCount++;
                    }
                }
                catch (LedgerStateMismatchException)
                {
                    result.DivergenceCount++;
                    result.FailureCount++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "LEDGER_STATE_MACHINE: Batch transition failed for {KoreId}",
                        request.KoreId);
                    result.FailureCount++;
                }
            }

            result.Results = results;
            result.Success = result.FailureCount == 0;

            return result;
        }

        private BankSlaConfiguration GetBankSlaConfigurationInternal(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift))
            {
                return _defaultSlaConfig;
            }

            return _bankSlaConfigs.TryGetValue(bankSwift, out var config) ? config : _defaultSlaConfig;
        }

        private bool IsValidTransition(LedgerState from, LedgerState to)
        {
            return to == from + 1;
        }

        private async Task CheckAndThrowDivergenceAsync(
            LedgerStateRecord stateRecord,
            LedgerState targetState,
            BankSlaConfiguration bankConfig,
            DateTime now)
        {
            if (stateRecord.CurrentState == LedgerState.SETTLED && targetState == LedgerState.POSTED)
            {
                if (stateRecord.SettledToPostedSlaDeadline.HasValue && now > stateRecord.SettledToPostedSlaDeadline.Value)
                {
                    var exceededBy = now - stateRecord.SettledToPostedSlaDeadline.Value;

                    stateRecord.IsDivergent = true;
                    stateRecord.DivergenceType = "SETTLED_TO_POSTED_SLA_BREACH";
                    stateRecord.DivergenceClassification = bankConfig.DivergenceClassification;
                    stateRecord.DivergenceDetectedAt = now;

                    throw new LedgerStateMismatchException(
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        LedgerState.POSTED,
                        LedgerState.SETTLED,
                        "SETTLED_TO_POSTED_SLA_BREACH",
                        exceededBy,
                        bankConfig.DivergenceClassification);
                }
            }

            if (stateRecord.CurrentState == LedgerState.POSTED && targetState == LedgerState.AVAILABLE)
            {
                if (stateRecord.PostedToAvailableSlaDeadline.HasValue && now > stateRecord.PostedToAvailableSlaDeadline.Value)
                {
                    var exceededBy = now - stateRecord.PostedToAvailableSlaDeadline.Value;

                    stateRecord.IsDivergent = true;
                    stateRecord.DivergenceType = "POSTED_BUT_NOT_AVAILABLE";
                    stateRecord.DivergenceClassification = bankConfig.DivergenceClassification;
                    stateRecord.DivergenceDetectedAt = now;

                    throw new LedgerStateMismatchException(
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        LedgerState.AVAILABLE,
                        LedgerState.POSTED,
                        "POSTED_BUT_NOT_AVAILABLE",
                        exceededBy,
                        bankConfig.DivergenceClassification);
                }
            }

            if (stateRecord.CurrentState == LedgerState.AVAILABLE && targetState == LedgerState.SPENDABLE)
            {
                if (stateRecord.AvailableToSpendableSlaDeadline.HasValue && now > stateRecord.AvailableToSpendableSlaDeadline.Value)
                {
                    var exceededBy = now - stateRecord.AvailableToSpendableSlaDeadline.Value;

                    stateRecord.IsDivergent = true;
                    stateRecord.DivergenceType = "AVAILABLE_BUT_NOT_SPENDABLE";
                    stateRecord.DivergenceClassification = bankConfig.DivergenceClassification;
                    stateRecord.DivergenceDetectedAt = now;

                    throw new LedgerStateMismatchException(
                        stateRecord.KoreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        LedgerState.SPENDABLE,
                        LedgerState.AVAILABLE,
                        "AVAILABLE_BUT_NOT_SPENDABLE",
                        exceededBy,
                        bankConfig.DivergenceClassification);
                }
            }

            await Task.CompletedTask; // Production: async operation completed
        }

        private Task<string> GenerateLickSignatureAsync(
            string koreId,
            LedgerState state,
            DateTime timestamp,
            CancellationToken ct)
        {
            var payload = $"{koreId}|{state}|{timestamp:O}";
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payload, ts);
            return Task.FromResult(signature); // Production: sync result wrapped
        }
    }

    #region Models

    public class LedgerStateInitiateRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string? Imad { get; set; }
        public string? Omad { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? OriginatorAccount { get; set; }
        public string? OriginatorName { get; set; }
        public string? SettlementSystem { get; set; }
        public string? InitiatedBy { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class LedgerStateTransitionContext
    {
        public string? Actor { get; set; }
        public string? Reference { get; set; }
        public string? Notes { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class LedgerStateTransitionResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
        public bool Success { get; set; }
        public LedgerStateRecord? StateRecord { get; set; }
        public LedgerState? PreviousState { get; set; }
        public LedgerState? NewState { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public LedgerStateMismatchException? DivergenceException { get; set; }
    }

    public class LedgerStateRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string? Imad { get; set; }
        public string? Omad { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public LedgerState CurrentState { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? OriginatorAccount { get; set; }
        public string? OriginatorName { get; set; }
        public string? SettlementSystem { get; set; }
        public string? SlaProfile { get; set; }

        public DateTime? InitiatedAt { get; set; }
        public string? InitiatedLickSignature { get; set; }

        public DateTime? AcknowledgedAt { get; set; }
        public string? AcknowledgedLickSignature { get; set; }
        public string? AckReference { get; set; }

        public DateTime? SettledAt { get; set; }
        public string? SettledLickSignature { get; set; }
        public string? SettlementReference { get; set; }

        public DateTime? PostedAt { get; set; }
        public string? PostedLickSignature { get; set; }
        public string? PostingReference { get; set; }

        public DateTime? AvailableAt { get; set; }
        public string? AvailableLickSignature { get; set; }

        public DateTime? SpendableAt { get; set; }
        public string? SpendableLickSignature { get; set; }

        public DateTime? SettledToPostedSlaDeadline { get; set; }
        public DateTime? PostedToAvailableSlaDeadline { get; set; }
        public DateTime? AvailableToSpendableSlaDeadline { get; set; }

        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceClassification { get; set; }
        public DateTime? DivergenceDetectedAt { get; set; }

        public bool IsComplete { get; set; }

        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public string? UpdatedBy { get; set; }

        public List<LedgerStateHistoryEntry> StateHistory { get; set; } = new();
    }

    public class LedgerStateHistoryEntry
    {
        public LedgerState State { get; set; }
        public DateTime Timestamp { get; set; }
        public string? LickSignature { get; set; }
        public string? Actor { get; set; }
        public string? Reference { get; set; }
        public string? Notes { get; set; }
    }

    public class BankSlaConfiguration
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string SlaProfile { get; set; } = string.Empty;
        public double SettledToPostedSlaHours { get; set; }
        public double PostedToAvailableSlaHours { get; set; }
        public double AvailableToSpendableSlaHours { get; set; }
        public double EarlyEscalationHours { get; set; }
        public string DivergenceClassification { get; set; } = string.Empty;
        public string DossierEmphasis { get; set; } = string.Empty;
        public string[] PreferredExitRoutes { get; set; } = Array.Empty<string>();
    }

    public class LedgerStateDivergenceResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
        public bool Success { get; set; }
        public LedgerState CurrentState { get; set; }
        public string? BankSwift { get; set; }
        public string? SlaProfile { get; set; }
        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceClassification { get; set; }
        public TimeSpan? SlaExceededBy { get; set; }
        public string? RecommendedAction { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LedgerStateAuditResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime RetrievedAt { get; set; }
        public bool Success { get; set; }
        public LedgerStateRecord? StateRecord { get; set; }
        public List<LedgerStateHistoryEntry>? StateHistory { get; set; }
        public int TotalTransitions { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LedgerStateBatchRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public LedgerState TargetState { get; set; }
        public LedgerStateTransitionContext Context { get; set; } = new();
    }

    public class LedgerStateBatchResult
    {
        public DateTime ProcessedAt { get; set; }
        public bool Success { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int DivergenceCount { get; set; }
        public List<LedgerStateTransitionResult>? Results { get; set; }
    }

    #endregion
}

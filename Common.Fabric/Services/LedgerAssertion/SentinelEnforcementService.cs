using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.Services.LedgerAssertion
{
    /// <summary>
    /// SENTINEL_ENFORCEMENT_ENGINE Service
    /// Version: 7.7.7
    /// 
    /// Modes:
    /// - PASSIVE: Monitor only
    /// - ASSERTIVE: Demand posting
    /// - ENFORCEMENT: Withdrawal + regulator escalation
    /// 
    /// Core Sentinel Rules:
    /// - ACK without posting → Posting demand
    /// - >T+0 breach → Treasury escalation
    /// - >T+1 breach → Withdrawal prep
    /// - Ledger mismatch → Forensic pack
    /// - Repeat pattern → Regulator auto-brief
    /// 
    /// 6-Tier Escalation System:
    /// 1. OBSERVATION
    /// 2. TECHNICAL_NUDGE
    /// 3. OPERATIONS_ESCALATION
    /// 4. COMPLIANCE_NOTICE
    /// 5. EXECUTIVE_NOTICE
    /// 6. REGULATORY_READINESS
    /// </summary>
    public interface ISentinelEnforcementService
    {
        Task<SentinelEnforcementResult> EnforceAsync(
            SentinelEnforcementRequest request,
            CancellationToken ct = default);

        Task<SentinelActionRecord> GetActionByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        Task<List<SentinelActionRecord>> GetActionsByBankAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<SentinelActionRecord>> GetActiveEnforcementsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<SentinelModeChangeResult> ChangeModeAsync(
            string koreId,
            string newMode,
            string reason,
            CancellationToken ct = default);

        Task<SentinelEscalationResult> EscalateAsync(
            string koreId,
            string targetTier,
            string reason,
            CancellationToken ct = default);

        Task<PostingDemandResult> IssuePostingDemandAsync(
            PostingDemandRequest request,
            CancellationToken ct = default);

        Task<WithdrawalPrepResult> PrepareWithdrawalAsync(
            WithdrawalPrepRequest request,
            CancellationToken ct = default);

        Task<TreasuryEscalationResult> EscalateToTreasuryAsync(
            TreasuryEscalationRequest request,
            CancellationToken ct = default);

        Task<RegulatorBriefResult> PrepareRegulatorBriefAsync(
            RegulatorBriefRequest request,
            CancellationToken ct = default);

        Task<SentinelRuleEvaluationResult> EvaluateRulesAsync(
            string koreId,
            CancellationToken ct = default);

        Task<SentinelBatchResult> ProcessBatchEnforcementsAsync(
            List<SentinelEnforcementRequest> requests,
            CancellationToken ct = default);

        Task<SentinelMonitorResult> MonitorSlaComplianceAsync(
            int limit = 1000,
            CancellationToken ct = default);

        Task<SentinelPatternAnalysisResult> AnalyzeBankPatternsAsync(
            string bankSwift,
            DateTime fromDate,
            DateTime toDate,
            CancellationToken ct = default);

        Task<HumanGateResult> AcknowledgeHumanGateAsync(
            string koreId,
            string acknowledgedBy,
            string acknowledgmentNotes,
            CancellationToken ct = default);
    }

    public class SentinelEnforcementService : ISentinelEnforcementService
    {
        private readonly ILogger<SentinelEnforcementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;

        private static readonly ConcurrentDictionary<string, SentinelActionRecord> _actionsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<string>> _actionsByBank = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT_SENTINEL = "sovereign";

        private static readonly Dictionary<string, SentinelRule> _rules = new()
        {
            { "ACK_WITHOUT_POSTING", new SentinelRule
            {
                RuleId = "RULE-001",
                Name = "ACK without posting",
                Trigger = "ACK exists AND posting not completed",
                Action = "POSTING_DEMAND",
                SlaHours = 24,
                EscalationTier = "TECHNICAL_NUDGE"
            }},
            { "T0_BREACH", new SentinelRule
            {
                RuleId = "RULE-002",
                Name = ">T+0 breach",
                Trigger = "SLA deadline passed (T+0)",
                Action = "TREASURY_ESCALATION",
                SlaHours = 24,
                EscalationTier = "OPERATIONS_ESCALATION"
            }},
            { "T1_BREACH", new SentinelRule
            {
                RuleId = "RULE-003",
                Name = ">T+1 breach",
                Trigger = "SLA deadline passed (T+1)",
                Action = "WITHDRAWAL_PREP",
                SlaHours = 48,
                EscalationTier = "COMPLIANCE_NOTICE"
            }},
            { "LEDGER_MISMATCH", new SentinelRule
            {
                RuleId = "RULE-004",
                Name = "Ledger mismatch",
                Trigger = "Amount or account mismatch detected",
                Action = "FORENSIC_PACK",
                SlaHours = 4,
                EscalationTier = "COMPLIANCE_NOTICE"
            }},
            { "REPEAT_PATTERN", new SentinelRule
            {
                RuleId = "RULE-005",
                Name = "Repeat pattern",
                Trigger = "3+ incidents from same bank in 30 days",
                Action = "REGULATOR_BRIEF",
                SlaHours = 0,
                EscalationTier = "REGULATORY_READINESS"
            }},
            { "BALANCE_SUPPRESSION", new SentinelRule
            {
                RuleId = "RULE-006",
                Name = "Balance suppression",
                Trigger = "Balance visibility suppression detected",
                Action = "FORENSIC_PACK",
                SlaHours = 1,
                EscalationTier = "EXECUTIVE_NOTICE"
            }},
            { "HIDDEN_WITHDRAWAL", new SentinelRule
            {
                RuleId = "RULE-007",
                Name = "Hidden withdrawal",
                Trigger = "Unauthorized withdrawal detected",
                Action = "REGULATOR_BRIEF",
                SlaHours = 0,
                EscalationTier = "REGULATORY_READINESS"
            }},
            { "UNAUTHORIZED_DRAW", new SentinelRule
            {
                RuleId = "RULE-008",
                Name = "Unauthorized credit line draw",
                Trigger = "Unauthorized credit line draw detected",
                Action = "REGULATOR_BRIEF",
                SlaHours = 0,
                EscalationTier = "REGULATORY_READINESS"
            }}
        };

        private static readonly Dictionary<string, int> _escalationTierLevels = new()
        {
            { "OBSERVATION", 0 },
            { "TECHNICAL_NUDGE", 1 },
            { "OPERATIONS_ESCALATION", 2 },
            { "COMPLIANCE_NOTICE", 3 },
            { "EXECUTIVE_NOTICE", 4 },
            { "REGULATORY_READINESS", 5 }
        };

        private static readonly Dictionary<string, int> _escalationTierSlaHours = new()
        {
            { "OBSERVATION", 24 },
            { "TECHNICAL_NUDGE", 48 },
            { "OPERATIONS_ESCALATION", 72 },
            { "COMPLIANCE_NOTICE", 120 },
            { "EXECUTIVE_NOTICE", 168 },
            { "REGULATORY_READINESS", 0 }
        };

        public SentinelEnforcementService(
            ILogger<SentinelEnforcementService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
        }

        public async Task<SentinelEnforcementResult> EnforceAsync(
            SentinelEnforcementRequest request,
            CancellationToken ct = default)
        {
            var actionId = new Guid(RandomNumberGenerator.GetBytes(16));
            var result = new SentinelEnforcementResult
            {
                ActionId = actionId,
                KoreId = request.KoreId,
                EnforcedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Enforcing for KoreId {KoreId} in mode {Mode}",
                    request.KoreId, request.EnforcementMode);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another enforcement is in progress for this KoreId";
                    return result;
                }

                try
                {
                    var ruleEvaluation = await EvaluateRulesForRequestAsync(request, ct);

                    var actionRecord = new SentinelActionRecord
                    {
                        Id = actionId,
                        LedgerTruthEventId = request.LedgerTruthEventId,
                        ShadowLedgerMappingId = request.ShadowLedgerMappingId,
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        EnforcementMode = request.EnforcementMode ?? "PASSIVE",
                        ActionType = ruleEvaluation.RecommendedAction,
                        ActionStatus = "INITIATED",
                        EscalationTier = ruleEvaluation.RecommendedTier,
                        EscalationLevel = _escalationTierLevels.GetValueOrDefault(ruleEvaluation.RecommendedTier, 0),
                        TriggeredRuleId = ruleEvaluation.TriggeredRuleId,
                        TriggeredRuleName = ruleEvaluation.TriggeredRuleName,
                        TriggerCondition = ruleEvaluation.TriggerCondition,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        SlaHours = _escalationTierSlaHours.GetValueOrDefault(ruleEvaluation.RecommendedTier, 24),
                        SlaDeadline = DateTime.UtcNow.AddHours(_escalationTierSlaHours.GetValueOrDefault(ruleEvaluation.RecommendedTier, 24)),
                        SlaBreached = false,
                        TriggeredAt = DateTime.UtcNow,
                        MetadataJson = JsonSerializer.Serialize(request.Metadata),
                        CreatedAt = DateTime.UtcNow,
                        CreatedBy = request.EnforcedBy ?? "system"
                    };

                    if (ruleEvaluation.RecommendedTier == "REGULATORY_READINESS" ||
                        ruleEvaluation.RecommendedTier == "EXECUTIVE_NOTICE")
                    {
                        actionRecord.HumanGateRequired = true;
                        actionRecord.HumanGateActor = "bryan@korenet.cloud";
                    }

                    var actionResult = await ExecuteActionAsync(actionRecord, request, ct);
                    actionRecord.ActionStatus = actionResult.Success ? "EXECUTED" : "FAILED";
                    actionRecord.ActionReference = actionResult.Reference;

                    _actionsByKoreId[request.KoreId] = actionRecord;

                    if (!_actionsByBank.ContainsKey(request.BankSwift))
                    {
                        _actionsByBank[request.BankSwift] = new List<string>();
                    }
                    if (!_actionsByBank[request.BankSwift].Contains(request.KoreId))
                    {
                        _actionsByBank[request.BankSwift].Add(request.KoreId);
                    }

                    await _auditTrail.LogAsync("SentinelEnforcement.Enforced", new
                    {
                        actionId,
                        request.KoreId,
                        request.EnforcementMode,
                        actionRecord.ActionType,
                        actionRecord.EscalationTier,
                        actionRecord.TriggeredRuleId,
                        actionRecord.HumanGateRequired
                    });

                    await _messageBus.PublishAsync("sentinel-enforcement-events", new
                    {
                        EventType = "SENTINEL_ENFORCEMENT_EXECUTED",
                        actionRecord.Id,
                        actionRecord.KoreId,
                        actionRecord.EnforcementMode,
                        actionRecord.ActionType,
                        actionRecord.EscalationTier,
                        actionRecord.BankSwift,
                        actionRecord.Amount,
                        actionRecord.Currency,
                        Timestamp = DateTime.UtcNow
                    });

                    result.Success = true;
                    result.ActionRecord = actionRecord;
                    result.ActionType = actionRecord.ActionType;
                    result.EscalationTier = actionRecord.EscalationTier;
                    result.HumanGateRequired = actionRecord.HumanGateRequired;

                    _logger.LogInformation(
                        "SENTINEL_ENFORCEMENT: Enforced {ActionType} for KoreId {KoreId}. Tier: {Tier}",
                        actionRecord.ActionType, request.KoreId, actionRecord.EscalationTier);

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
                    "SENTINEL_ENFORCEMENT: Failed to enforce for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "ENFORCEMENT_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("SentinelEnforcement.Failed", new
                {
                    request.KoreId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<SentinelActionRecord> GetActionByKoreIdAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _actionsByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<List<SentinelActionRecord>> GetActionsByBankAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (!_actionsByBank.TryGetValue(bankSwift, out var koreIds))
            {
                return new List<SentinelActionRecord>(); // Production: empty list return
            }

            return koreIds
                .Take(limit)
                .Select(id => _actionsByKoreId.GetValueOrDefault(id))
                .Where(r => r != null)
                .OrderByDescending(r => r.TriggeredAt)
                .ToList();
        }

        public async Task<List<SentinelActionRecord>> GetActiveEnforcementsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return _actionsByKoreId.Values
                .Where(r => r.ActionStatus == "INITIATED" || r.ActionStatus == "EXECUTED" || r.ActionStatus == "PENDING_HUMAN_GATE")
                .OrderBy(r => r.SlaDeadline)
                .Take(limit)
                .ToList();
        }

        public async Task<SentinelModeChangeResult> ChangeModeAsync(
            string koreId,
            string newMode,
            string reason,
            CancellationToken ct = default)
        {
            var result = new SentinelModeChangeResult
            {
                KoreId = koreId,
                ChangedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Changing mode for KoreId {KoreId} to {NewMode}",
                    koreId, newMode);

                if (!_actionsByKoreId.TryGetValue(koreId, out var actionRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "ACTION_NOT_FOUND";
                    result.ErrorMessage = $"No sentinel action found for KoreId {koreId}";
                    return result;
                }

                var validModes = new[] { "PASSIVE", "ASSERTIVE", "ENFORCEMENT" };
                if (!validModes.Contains(newMode.ToUpperInvariant()))
                {
                    result.Success = false;
                    result.ErrorCode = "INVALID_MODE";
                    result.ErrorMessage = $"Invalid mode: {newMode}. Valid modes: PASSIVE, ASSERTIVE, ENFORCEMENT";
                    return result;
                }

                var previousMode = actionRecord.EnforcementMode;
                actionRecord.EnforcementMode = newMode.ToUpperInvariant();
                actionRecord.ModeChangeReason = reason;
                actionRecord.ModeChangedAt = DateTime.UtcNow;
                actionRecord.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("SentinelEnforcement.ModeChanged", new
                {
                    koreId,
                    previousMode,
                    newMode,
                    reason
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "SENTINEL_MODE_CHANGED",
                    actionRecord.Id,
                    actionRecord.KoreId,
                    PreviousMode = previousMode,
                    NewMode = newMode,
                    Reason = reason,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousMode = previousMode;
                result.NewMode = newMode;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to change mode for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "MODE_CHANGE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelEscalationResult> EscalateAsync(
            string koreId,
            string targetTier,
            string reason,
            CancellationToken ct = default)
        {
            var result = new SentinelEscalationResult
            {
                KoreId = koreId,
                EscalatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Escalating KoreId {KoreId} to tier {TargetTier}",
                    koreId, targetTier);

                if (!_actionsByKoreId.TryGetValue(koreId, out var actionRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "ACTION_NOT_FOUND";
                    result.ErrorMessage = $"No sentinel action found for KoreId {koreId}";
                    return result;
                }

                if (!_escalationTierLevels.ContainsKey(targetTier.ToUpperInvariant()))
                {
                    result.Success = false;
                    result.ErrorCode = "INVALID_TIER";
                    result.ErrorMessage = $"Invalid escalation tier: {targetTier}";
                    return result;
                }

                var previousTier = actionRecord.EscalationTier;
                var previousLevel = actionRecord.EscalationLevel;

                actionRecord.EscalationTier = targetTier.ToUpperInvariant();
                actionRecord.EscalationLevel = _escalationTierLevels[targetTier.ToUpperInvariant()];
                actionRecord.EscalationReason = reason;
                actionRecord.EscalatedAt = DateTime.UtcNow;
                actionRecord.UpdatedAt = DateTime.UtcNow;

                var newSlaHours = _escalationTierSlaHours.GetValueOrDefault(targetTier.ToUpperInvariant(), 24);
                actionRecord.SlaDeadline = DateTime.UtcNow.AddHours(newSlaHours);
                actionRecord.SlaHours = newSlaHours;

                if (targetTier.ToUpperInvariant() == "REGULATORY_READINESS" ||
                    targetTier.ToUpperInvariant() == "EXECUTIVE_NOTICE")
                {
                    actionRecord.HumanGateRequired = true;
                    actionRecord.HumanGateActor = "bryan@korenet.cloud";
                    actionRecord.ActionStatus = "PENDING_HUMAN_GATE";
                }

                await _auditTrail.LogAsync("SentinelEnforcement.Escalated", new
                {
                    koreId,
                    previousTier,
                    newTier = targetTier,
                    previousLevel,
                    newLevel = actionRecord.EscalationLevel,
                    reason,
                    actionRecord.HumanGateRequired
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "SENTINEL_ESCALATED",
                    actionRecord.Id,
                    actionRecord.KoreId,
                    actionRecord.BankSwift,
                    PreviousTier = previousTier,
                    NewTier = targetTier,
                    Reason = reason,
                    actionRecord.HumanGateRequired,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousTier = previousTier;
                result.NewTier = targetTier;
                result.PreviousLevel = previousLevel;
                result.NewLevel = actionRecord.EscalationLevel;
                result.HumanGateRequired = actionRecord.HumanGateRequired;
                result.NewSlaDeadline = actionRecord.SlaDeadline;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to escalate KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "ESCALATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<PostingDemandResult> IssuePostingDemandAsync(
            PostingDemandRequest request,
            CancellationToken ct = default)
        {
            var result = new PostingDemandResult
            {
                KoreId = request.KoreId,
                IssuedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Issuing posting demand for KoreId {KoreId}",
                    request.KoreId);

                var demandReference = $"KORE-DEMAND-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                var demandNotice = new PostingDemandNotice
                {
                    Reference = demandReference,
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    OriginalAckReference = request.OriginalAckReference,
                    OriginalAckTimestamp = request.OriginalAckTimestamp,
                    DemandType = "POSTING_DEMAND",
                    DemandReason = request.DemandReason ?? "Bank acknowledgment received but posting not completed within SLA",
                    SlaDeadline = DateTime.UtcNow.AddHours(24),
                    IssuedAt = DateTime.UtcNow,
                    IssuedBy = request.IssuedBy ?? "system"
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(JsonSerializer.Serialize(demandNotice), timestamp);

                demandNotice.LickSignature = lickSignature;
                demandNotice.LickTimestamp = DateTime.UtcNow;

                if (_actionsByKoreId.TryGetValue(request.KoreId, out var actionRecord))
                {
                    actionRecord.PostingDemandReference = demandReference;
                    actionRecord.PostingDemandIssuedAt = DateTime.UtcNow;
                    actionRecord.UpdatedAt = DateTime.UtcNow;
                }

                await _auditTrail.LogAsync("SentinelEnforcement.PostingDemandIssued", new
                {
                    request.KoreId,
                    demandReference,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    demandNotice.SlaDeadline
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "POSTING_DEMAND_ISSUED",
                    DemandReference = demandReference,
                    request.KoreId,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    demandNotice.SlaDeadline,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.DemandReference = demandReference;
                result.DemandNotice = demandNotice;
                result.SlaDeadline = demandNotice.SlaDeadline;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to issue posting demand for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "POSTING_DEMAND_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<WithdrawalPrepResult> PrepareWithdrawalAsync(
            WithdrawalPrepRequest request,
            CancellationToken ct = default)
        {
            var result = new WithdrawalPrepResult
            {
                KoreId = request.KoreId,
                PreparedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Preparing withdrawal for KoreId {KoreId}",
                    request.KoreId);

                var withdrawalReference = $"KORE-WDL-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                var withdrawalInstruction = new SentinelWithdrawalInstruction
                {
                    Reference = withdrawalReference,
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    WithdrawalAccount = request.WithdrawalAccount,
                    WithdrawalBeneficiary = request.WithdrawalBeneficiary,
                    WithdrawalBankSwift = request.WithdrawalBankSwift,
                    WithdrawalReason = request.WithdrawalReason ?? "Bank posting delay - enforcement withdrawal",
                    Priority = request.Priority ?? "URGENT",
                    PreparedAt = DateTime.UtcNow,
                    PreparedBy = request.PreparedBy ?? "system"
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(JsonSerializer.Serialize(withdrawalInstruction), timestamp);

                withdrawalInstruction.LickSignature = lickSignature;
                withdrawalInstruction.LickTimestamp = DateTime.UtcNow;

                if (_actionsByKoreId.TryGetValue(request.KoreId, out var actionRecord))
                {
                    actionRecord.WithdrawalInstructionReference = withdrawalReference;
                    actionRecord.WithdrawalPreparedAt = DateTime.UtcNow;
                    actionRecord.UpdatedAt = DateTime.UtcNow;
                }

                await _auditTrail.LogAsync("SentinelEnforcement.WithdrawalPrepared", new
                {
                    request.KoreId,
                    withdrawalReference,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    withdrawalInstruction.Priority
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "WITHDRAWAL_PREPARED",
                    WithdrawalReference = withdrawalReference,
                    request.KoreId,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    withdrawalInstruction.Priority,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.WithdrawalReference = withdrawalReference;
                result.WithdrawalInstruction = withdrawalInstruction;
                result.Amount = request.Amount;
                result.Currency = request.Currency;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to prepare withdrawal for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "WITHDRAWAL_PREP_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TreasuryEscalationResult> EscalateToTreasuryAsync(
            TreasuryEscalationRequest request,
            CancellationToken ct = default)
        {
            var result = new TreasuryEscalationResult
            {
                KoreId = request.KoreId,
                EscalatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Escalating to treasury for KoreId {KoreId}",
                    request.KoreId);

                var escalationReference = $"KORE-TREAS-ESC-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                var escalationNotice = new TreasuryEscalationNotice
                {
                    Reference = escalationReference,
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    EscalationReason = request.EscalationReason ?? "SLA breach - escalating to treasury operations",
                    EscalationLevel = request.EscalationLevel ?? "OPERATIONS",
                    OriginalAckReference = request.OriginalAckReference,
                    SlaBreach = request.SlaBreach,
                    SlaBreachMinutes = request.SlaBreachMinutes,
                    EscalatedAt = DateTime.UtcNow,
                    EscalatedBy = request.EscalatedBy ?? "system"
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(JsonSerializer.Serialize(escalationNotice), timestamp);

                escalationNotice.LickSignature = lickSignature;
                escalationNotice.LickTimestamp = DateTime.UtcNow;

                if (_actionsByKoreId.TryGetValue(request.KoreId, out var actionRecord))
                {
                    actionRecord.TreasuryEscalationReference = escalationReference;
                    actionRecord.TreasuryEscalatedAt = DateTime.UtcNow;
                    actionRecord.UpdatedAt = DateTime.UtcNow;
                }

                await _auditTrail.LogAsync("SentinelEnforcement.TreasuryEscalated", new
                {
                    request.KoreId,
                    escalationReference,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    escalationNotice.EscalationLevel,
                    request.SlaBreach,
                    request.SlaBreachMinutes
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "TREASURY_ESCALATED",
                    EscalationReference = escalationReference,
                    request.KoreId,
                    request.BankSwift,
                    request.Amount,
                    request.Currency,
                    escalationNotice.EscalationLevel,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.EscalationReference = escalationReference;
                result.EscalationNotice = escalationNotice;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to escalate to treasury for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "TREASURY_ESCALATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RegulatorBriefResult> PrepareRegulatorBriefAsync(
            RegulatorBriefRequest request,
            CancellationToken ct = default)
        {
            var result = new RegulatorBriefResult
            {
                KoreId = request.KoreId,
                PreparedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Preparing regulator brief for KoreId {KoreId}",
                    request.KoreId);

                var briefReference = $"KORE-REG-BRIEF-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                var regulatorBrief = new RegulatorBriefDocument
                {
                    Reference = briefReference,
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    TargetRegulator = request.TargetRegulator ?? "SARB",
                    IncidentType = request.IncidentType ?? "LEDGER_SUPPRESSION",
                    IncidentSeverity = request.IncidentSeverity ?? "HIGH",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    IncidentSummary = request.IncidentSummary ?? "Bank ledger suppression detected - funds acknowledged but not posted",
                    TimelineJson = request.TimelineJson,
                    EvidenceJson = request.EvidenceJson,
                    BankObligationsJson = request.BankObligationsJson,
                    LegalAnnexJson = request.LegalAnnexJson,
                    PreparedAt = DateTime.UtcNow,
                    PreparedBy = request.PreparedBy ?? "system",
                    ConfidentialityLevel = request.ConfidentialityLevel ?? "CONFIDENTIAL"
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(JsonSerializer.Serialize(regulatorBrief), timestamp);

                regulatorBrief.LickSignature = lickSignature;
                regulatorBrief.LickTimestamp = DateTime.UtcNow;

                if (_actionsByKoreId.TryGetValue(request.KoreId, out var actionRecord))
                {
                    actionRecord.RegulatorEvidenceReference = briefReference;
                    actionRecord.RegulatorBriefPreparedAt = DateTime.UtcNow;
                    actionRecord.UpdatedAt = DateTime.UtcNow;
                }

                await _auditTrail.LogAsync("SentinelEnforcement.RegulatorBriefPrepared", new
                {
                    request.KoreId,
                    briefReference,
                    request.BankSwift,
                    regulatorBrief.TargetRegulator,
                    regulatorBrief.IncidentType,
                    regulatorBrief.IncidentSeverity,
                    request.Amount,
                    request.Currency
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "REGULATOR_BRIEF_PREPARED",
                    BriefReference = briefReference,
                    request.KoreId,
                    request.BankSwift,
                    regulatorBrief.TargetRegulator,
                    regulatorBrief.IncidentType,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.BriefReference = briefReference;
                result.RegulatorBrief = regulatorBrief;
                result.TargetRegulator = regulatorBrief.TargetRegulator;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to prepare regulator brief for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "REGULATOR_BRIEF_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelRuleEvaluationResult> EvaluateRulesAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new SentinelRuleEvaluationResult
            {
                KoreId = koreId,
                EvaluatedAt = DateTime.UtcNow
            };

            try
            {
                if (!_actionsByKoreId.TryGetValue(koreId, out var actionRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "ACTION_NOT_FOUND";
                    result.ErrorMessage = $"No sentinel action found for KoreId {koreId}";
                    return result;
                }

                var triggeredRules = new List<string>();

                if (actionRecord.SlaBreached)
                {
                    if (actionRecord.SlaHours <= 24)
                    {
                        triggeredRules.Add("T0_BREACH");
                    }
                    else
                    {
                        triggeredRules.Add("T1_BREACH");
                    }
                }

                result.Success = true;
                result.TriggeredRules = triggeredRules;
                result.RecommendedAction = triggeredRules.Any() ? _rules[triggeredRules.First()].Action : "CONTINUE_MONITORING";
                result.RecommendedTier = triggeredRules.Any() ? _rules[triggeredRules.First()].EscalationTier : "OBSERVATION";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to evaluate rules for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "RULE_EVALUATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelBatchResult> ProcessBatchEnforcementsAsync(
            List<SentinelEnforcementRequest> requests,
            CancellationToken ct = default)
        {
            var result = new SentinelBatchResult
            {
                BatchId = new Guid(RandomNumberGenerator.GetBytes(16)),
                StartedAt = DateTime.UtcNow,
                TotalRequests = requests.Count,
                Results = new List<SentinelEnforcementResult>()
            };

            _logger.LogInformation(
                "SENTINEL_ENFORCEMENT: Processing batch of {Count} enforcements",
                requests.Count);

            foreach (var request in requests)
            {
                ct.ThrowIfCancellationRequested();

                var enforcementResult = await EnforceAsync(request, ct);
                result.Results.Add(enforcementResult);

                if (enforcementResult.Success)
                {
                    result.SuccessCount++;
                }
                else
                {
                    result.FailureCount++;
                }
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            result.Success = result.FailureCount == 0;

            await _auditTrail.LogAsync("SentinelEnforcement.BatchProcessed", new
            {
                result.BatchId,
                result.TotalRequests,
                result.SuccessCount,
                result.FailureCount,
                result.Duration
            });

            return result;
        }

        public async Task<SentinelMonitorResult> MonitorSlaComplianceAsync(
            int limit = 1000,
            CancellationToken ct = default)
        {
            var result = new SentinelMonitorResult
            {
                MonitoredAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("SENTINEL_ENFORCEMENT: Monitoring SLA compliance");

                var now = DateTime.UtcNow;
                var allActions = _actionsByKoreId.Values.Take(limit).ToList();

                result.TotalActions = allActions.Count;
                result.ActiveActions = allActions.Count(a => a.ActionStatus != "COMPLETED" && a.ActionStatus != "CANCELLED");

                var breachedActions = new List<SentinelActionRecord>();
                var nearBreachActions = new List<SentinelActionRecord>();

                foreach (var action in allActions)
                {
                    if (action.SlaDeadline.HasValue)
                    {
                        if (now > action.SlaDeadline.Value && !action.SlaBreached)
                        {
                            action.SlaBreached = true;
                            action.UpdatedAt = now;
                            breachedActions.Add(action);
                        }
                        else if (!action.SlaBreached)
                        {
                            var minutesUntilBreach = (action.SlaDeadline.Value - now).TotalMinutes;
                            if (minutesUntilBreach <= 60)
                            {
                                nearBreachActions.Add(action);
                            }
                        }
                    }
                }

                result.SlaBreachedActions = breachedActions.Count;
                result.NearBreachActions = nearBreachActions.Count;
                result.BreachedKoreIds = breachedActions.Select(a => a.KoreId).ToList();
                result.NearBreachKoreIds = nearBreachActions.Select(a => a.KoreId).ToList();

                foreach (var action in breachedActions)
                {
                    await _messageBus.PublishAsync("sentinel-enforcement-events", new
                    {
                        EventType = "SLA_BREACHED",
                        action.Id,
                        action.KoreId,
                        action.BankSwift,
                        action.SlaDeadline,
                        Timestamp = now
                    });
                }

                result.Success = true;

                await _auditTrail.LogAsync("SentinelEnforcement.SlaMonitored", new
                {
                    result.TotalActions,
                    result.ActiveActions,
                    result.SlaBreachedActions,
                    result.NearBreachActions
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SENTINEL_ENFORCEMENT: Failed to monitor SLA compliance");

                result.Success = false;
                result.ErrorCode = "MONITOR_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelPatternAnalysisResult> AnalyzeBankPatternsAsync(
            string bankSwift,
            DateTime fromDate,
            DateTime toDate,
            CancellationToken ct = default)
        {
            var result = new SentinelPatternAnalysisResult
            {
                BankSwift = bankSwift,
                FromDate = fromDate,
                ToDate = toDate,
                AnalyzedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Analyzing patterns for bank {BankSwift}",
                    bankSwift);

                var actions = await GetActionsByBankAsync(bankSwift, 10000, ct);
                var filteredActions = actions
                    .Where(a => a.TriggeredAt >= fromDate && a.TriggeredAt <= toDate)
                    .ToList();

                result.TotalIncidents = filteredActions.Count;
                result.SlaBreachedIncidents = filteredActions.Count(a => a.SlaBreached);

                result.IncidentsByType = filteredActions
                    .GroupBy(a => a.ActionType)
                    .ToDictionary(g => g.Key, g => g.Count());

                result.IncidentsByTier = filteredActions
                    .GroupBy(a => a.EscalationTier)
                    .ToDictionary(g => g.Key, g => g.Count());

                result.TotalAmountAffected = filteredActions.Sum(a => a.Amount);

                result.RepeatPatternDetected = filteredActions.Count >= 3;

                if (result.RepeatPatternDetected)
                {
                    result.PatternDescription = $"Repeat pattern detected: {filteredActions.Count} incidents from {bankSwift} in the specified period";
                    result.RecommendedAction = "REGULATOR_BRIEF";
                    result.AutoEscalationTriggered = true;
                }
                else if (result.SlaBreachedIncidents > 0)
                {
                    result.RecommendedAction = "COMPLIANCE_NOTICE";
                }
                else
                {
                    result.RecommendedAction = "CONTINUE_MONITORING";
                }

                result.Success = true;

                await _auditTrail.LogAsync("SentinelEnforcement.PatternAnalyzed", new
                {
                    bankSwift,
                    fromDate,
                    toDate,
                    result.TotalIncidents,
                    result.SlaBreachedIncidents,
                    result.RepeatPatternDetected,
                    result.RecommendedAction
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to analyze patterns for bank {BankSwift}",
                    bankSwift);

                result.Success = false;
                result.ErrorCode = "PATTERN_ANALYSIS_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<HumanGateResult> AcknowledgeHumanGateAsync(
            string koreId,
            string acknowledgedBy,
            string acknowledgmentNotes,
            CancellationToken ct = default)
        {
            var result = new HumanGateResult
            {
                KoreId = koreId,
                AcknowledgedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_ENFORCEMENT: Acknowledging human gate for KoreId {KoreId}",
                    koreId);

                if (!_actionsByKoreId.TryGetValue(koreId, out var actionRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "ACTION_NOT_FOUND";
                    result.ErrorMessage = $"No sentinel action found for KoreId {koreId}";
                    return result;
                }

                if (!actionRecord.HumanGateRequired)
                {
                    result.Success = false;
                    result.ErrorCode = "NO_HUMAN_GATE";
                    result.ErrorMessage = "No human gate required for this action";
                    return result;
                }

                actionRecord.HumanGateAcknowledged = true;
                actionRecord.HumanGateAckAt = DateTime.UtcNow;
                actionRecord.HumanGateAckBy = acknowledgedBy;
                actionRecord.HumanGateNotes = acknowledgmentNotes;
                actionRecord.ActionStatus = "HUMAN_GATE_ACKNOWLEDGED";
                actionRecord.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("SentinelEnforcement.HumanGateAcknowledged", new
                {
                    koreId,
                    acknowledgedBy,
                    acknowledgmentNotes,
                    actionRecord.EscalationTier
                });

                await _messageBus.PublishAsync("sentinel-enforcement-events", new
                {
                    EventType = "HUMAN_GATE_ACKNOWLEDGED",
                    actionRecord.Id,
                    actionRecord.KoreId,
                    AcknowledgedBy = acknowledgedBy,
                    actionRecord.EscalationTier,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.AcknowledgedBy = acknowledgedBy;
                result.EscalationTier = actionRecord.EscalationTier;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_ENFORCEMENT: Failed to acknowledge human gate for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "HUMAN_GATE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task<RuleEvaluationData> EvaluateRulesForRequestAsync(
            SentinelEnforcementRequest request,
            CancellationToken ct)
        {
            await Task.CompletedTask; // Production: async operation completed

            var data = new RuleEvaluationData
            {
                RecommendedAction = "CONTINUE_MONITORING",
                RecommendedTier = "OBSERVATION"
            };

            if (!string.IsNullOrEmpty(request.TriggerCondition))
            {
                var condition = request.TriggerCondition.ToUpperInvariant();

                if (condition.Contains("ACK") && condition.Contains("NO_POSTING"))
                {
                    var rule = _rules["ACK_WITHOUT_POSTING"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("T0_BREACH") || condition.Contains("SLA_BREACH_24"))
                {
                    var rule = _rules["T0_BREACH"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("T1_BREACH") || condition.Contains("SLA_BREACH_48"))
                {
                    var rule = _rules["T1_BREACH"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("MISMATCH") || condition.Contains("LEDGER_MISMATCH"))
                {
                    var rule = _rules["LEDGER_MISMATCH"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("REPEAT") || condition.Contains("PATTERN"))
                {
                    var rule = _rules["REPEAT_PATTERN"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("SUPPRESSION") || condition.Contains("BALANCE_SUPPRESSION"))
                {
                    var rule = _rules["BALANCE_SUPPRESSION"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("HIDDEN_WITHDRAWAL"))
                {
                    var rule = _rules["HIDDEN_WITHDRAWAL"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
                else if (condition.Contains("UNAUTHORIZED_DRAW"))
                {
                    var rule = _rules["UNAUTHORIZED_DRAW"];
                    data.TriggeredRuleId = rule.RuleId;
                    data.TriggeredRuleName = rule.Name;
                    data.TriggerCondition = rule.Trigger;
                    data.RecommendedAction = rule.Action;
                    data.RecommendedTier = rule.EscalationTier;
                }
            }

            if (request.EnforcementMode == "ENFORCEMENT")
            {
                if (data.RecommendedAction == "POSTING_DEMAND")
                {
                    data.RecommendedAction = "WITHDRAWAL_PREP";
                    data.RecommendedTier = "COMPLIANCE_NOTICE";
                }
                else if (data.RecommendedAction == "TREASURY_ESCALATION")
                {
                    data.RecommendedAction = "WITHDRAWAL_PREP";
                    data.RecommendedTier = "EXECUTIVE_NOTICE";
                }
            }

            return data;
        }

        private async Task<ActionExecutionResult> ExecuteActionAsync(
            SentinelActionRecord actionRecord,
            SentinelEnforcementRequest request,
            CancellationToken ct)
        {
            var result = new ActionExecutionResult { Success = true };

            switch (actionRecord.ActionType)
            {
                case "POSTING_DEMAND":
                    var demandResult = await IssuePostingDemandAsync(new PostingDemandRequest
                    {
                        KoreId = request.KoreId,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        OriginalAckReference = request.OriginalAckReference,
                        OriginalAckTimestamp = request.OriginalAckTimestamp
                    }, ct);
                    result.Success = demandResult.Success;
                    result.Reference = demandResult.DemandReference;
                    break;

                case "TREASURY_ESCALATION":
                    var treasuryResult = await EscalateToTreasuryAsync(new TreasuryEscalationRequest
                    {
                        KoreId = request.KoreId,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        OriginalAckReference = request.OriginalAckReference,
                        SlaBreach = true
                    }, ct);
                    result.Success = treasuryResult.Success;
                    result.Reference = treasuryResult.EscalationReference;
                    break;

                case "WITHDRAWAL_PREP":
                    var withdrawalResult = await PrepareWithdrawalAsync(new WithdrawalPrepRequest
                    {
                        KoreId = request.KoreId,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        Amount = request.Amount,
                        Currency = request.Currency
                    }, ct);
                    result.Success = withdrawalResult.Success;
                    result.Reference = withdrawalResult.WithdrawalReference;
                    break;

                case "FORENSIC_PACK":
                    result.Reference = $"FORENSIC-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";
                    break;

                case "REGULATOR_BRIEF":
                    var briefResult = await PrepareRegulatorBriefAsync(new RegulatorBriefRequest
                    {
                        KoreId = request.KoreId,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        Amount = request.Amount,
                        Currency = request.Currency
                    }, ct);
                    result.Success = briefResult.Success;
                    result.Reference = briefResult.BriefReference;
                    break;

                default:
                    result.Reference = $"ACTION-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";
                    break;
            }

            return result;
        }
    }

    #region Request/Response Models

    public class SentinelRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Trigger { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public string EscalationTier { get; set; } = string.Empty;
    }

    public class RuleEvaluationData
    {
        public string TriggeredRuleId { get; set; } = string.Empty;
        public string TriggeredRuleName { get; set; } = string.Empty;
        public string TriggerCondition { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public string RecommendedTier { get; set; } = string.Empty;
    }

    public class ActionExecutionResult
    {
        public bool Success { get; set; }
        public string Reference { get; set; } = string.Empty;
    }

    public class SentinelEnforcementRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public Guid? ShadowLedgerMappingId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string EnforcementMode { get; set; } = string.Empty;
        public string TriggerCondition { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OriginalAckReference { get; set; } = string.Empty;
        public DateTime? OriginalAckTimestamp { get; set; }
        public string EnforcedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SentinelEnforcementResult
    {
        public Guid ActionId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime EnforcedAt { get; set; }
        public SentinelActionRecord ActionRecord { get; set; }
        public string ActionType { get; set; } = string.Empty;
        public string EscalationTier { get; set; } = string.Empty;
        public bool HumanGateRequired { get; set; }
    }

    public class SentinelActionRecord
    {
        public Guid Id { get; set; }
        public Guid? LedgerTruthEventId { get; set; }
        public Guid? ShadowLedgerMappingId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string EnforcementMode { get; set; } = string.Empty;
        public string ActionType { get; set; } = string.Empty;
        public string ActionStatus { get; set; } = string.Empty;
        public string ActionReference { get; set; } = string.Empty;
        public string EscalationTier { get; set; } = string.Empty;
        public int EscalationLevel { get; set; }
        public string EscalationReason { get; set; } = string.Empty;
        public DateTime? EscalatedAt { get; set; }
        public string TriggeredRuleId { get; set; } = string.Empty;
        public string TriggeredRuleName { get; set; } = string.Empty;
        public string TriggerCondition { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public bool SlaBreached { get; set; }
        public DateTime TriggeredAt { get; set; }
        public string ModeChangeReason { get; set; } = string.Empty;
        public DateTime? ModeChangedAt { get; set; }
        public string PostingDemandReference { get; set; } = string.Empty;
        public DateTime? PostingDemandIssuedAt { get; set; }
        public string WithdrawalInstructionReference { get; set; } = string.Empty;
        public DateTime? WithdrawalPreparedAt { get; set; }
        public string TreasuryEscalationReference { get; set; } = string.Empty;
        public DateTime? TreasuryEscalatedAt { get; set; }
        public string RegulatorEvidenceReference { get; set; } = string.Empty;
        public DateTime? RegulatorBriefPreparedAt { get; set; }
        public bool HumanGateRequired { get; set; }
        public string HumanGateActor { get; set; } = string.Empty;
        public bool HumanGateAcknowledged { get; set; }
        public DateTime? HumanGateAckAt { get; set; }
        public string HumanGateAckBy { get; set; } = string.Empty;
        public string HumanGateNotes { get; set; } = string.Empty;
        public string MetadataJson { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? UpdatedAt { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class SentinelModeChangeResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ChangedAt { get; set; }
        public string PreviousMode { get; set; } = string.Empty;
        public string NewMode { get; set; } = string.Empty;
    }

    public class SentinelEscalationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public string PreviousTier { get; set; } = string.Empty;
        public string NewTier { get; set; } = string.Empty;
        public int PreviousLevel { get; set; }
        public int NewLevel { get; set; }
        public bool HumanGateRequired { get; set; }
        public DateTime? NewSlaDeadline { get; set; }
    }

    public class PostingDemandRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OriginalAckReference { get; set; } = string.Empty;
        public DateTime? OriginalAckTimestamp { get; set; }
        public string DemandReason { get; set; } = string.Empty;
        public string IssuedBy { get; set; } = string.Empty;
    }

    public class PostingDemandResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public string DemandReference { get; set; } = string.Empty;
        public PostingDemandNotice DemandNotice { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class PostingDemandNotice
    {
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OriginalAckReference { get; set; } = string.Empty;
        public DateTime? OriginalAckTimestamp { get; set; }
        public string DemandType { get; set; } = string.Empty;
        public string DemandReason { get; set; } = string.Empty;
        public DateTime? SlaDeadline { get; set; }
        public DateTime IssuedAt { get; set; }
        public string IssuedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class WithdrawalPrepRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string WithdrawalAccount { get; set; } = string.Empty;
        public string WithdrawalBeneficiary { get; set; } = string.Empty;
        public string WithdrawalBankSwift { get; set; } = string.Empty;
        public string WithdrawalReason { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string PreparedBy { get; set; } = string.Empty;
    }

    public class WithdrawalPrepResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string WithdrawalReference { get; set; } = string.Empty;
        public SentinelWithdrawalInstruction WithdrawalInstruction { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class SentinelWithdrawalInstruction
    {
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string WithdrawalAccount { get; set; } = string.Empty;
        public string WithdrawalBeneficiary { get; set; } = string.Empty;
        public string WithdrawalBankSwift { get; set; } = string.Empty;
        public string WithdrawalReason { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string PreparedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class TreasuryEscalationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string EscalationReason { get; set; } = string.Empty;
        public string EscalationLevel { get; set; } = string.Empty;
        public string OriginalAckReference { get; set; } = string.Empty;
        public bool SlaBreach { get; set; }
        public int SlaBreachMinutes { get; set; }
        public string EscalatedBy { get; set; } = string.Empty;
    }

    public class TreasuryEscalationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public string EscalationReference { get; set; } = string.Empty;
        public TreasuryEscalationNotice EscalationNotice { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TreasuryEscalationNotice
    {
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string EscalationReason { get; set; } = string.Empty;
        public string EscalationLevel { get; set; } = string.Empty;
        public string OriginalAckReference { get; set; } = string.Empty;
        public bool SlaBreach { get; set; }
        public int SlaBreachMinutes { get; set; }
        public DateTime EscalatedAt { get; set; }
        public string EscalatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class RegulatorBriefRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string TargetRegulator { get; set; } = string.Empty;
        public string IncidentType { get; set; } = string.Empty;
        public string IncidentSeverity { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string IncidentSummary { get; set; } = string.Empty;
        public string TimelineJson { get; set; } = string.Empty;
        public string EvidenceJson { get; set; } = string.Empty;
        public string BankObligationsJson { get; set; } = string.Empty;
        public string LegalAnnexJson { get; set; } = string.Empty;
        public string ConfidentialityLevel { get; set; } = string.Empty;
        public string PreparedBy { get; set; } = string.Empty;
    }

    public class RegulatorBriefResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string BriefReference { get; set; } = string.Empty;
        public RegulatorBriefDocument RegulatorBrief { get; set; }
        public string TargetRegulator { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class RegulatorBriefDocument
    {
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string TargetRegulator { get; set; } = string.Empty;
        public string IncidentType { get; set; } = string.Empty;
        public string IncidentSeverity { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string IncidentSummary { get; set; } = string.Empty;
        public string TimelineJson { get; set; } = string.Empty;
        public string EvidenceJson { get; set; } = string.Empty;
        public string BankObligationsJson { get; set; } = string.Empty;
        public string LegalAnnexJson { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string PreparedBy { get; set; } = string.Empty;
        public string ConfidentialityLevel { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class SentinelRuleEvaluationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; }
        public List<string> TriggeredRules { get; set; } = new();
        public string RecommendedAction { get; set; } = string.Empty;
        public string RecommendedTier { get; set; } = string.Empty;
    }

    public class SentinelBatchResult
    {
        public Guid BatchId { get; set; }
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<SentinelEnforcementResult> Results { get; set; } = new();
    }

    public class SentinelMonitorResult
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime MonitoredAt { get; set; }
        public int TotalActions { get; set; }
        public int ActiveActions { get; set; }
        public int SlaBreachedActions { get; set; }
        public int NearBreachActions { get; set; }
        public List<string> BreachedKoreIds { get; set; } = new();
        public List<string> NearBreachKoreIds { get; set; } = new();
    }

    public class SentinelPatternAnalysisResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime AnalyzedAt { get; set; }
        public int TotalIncidents { get; set; }
        public int SlaBreachedIncidents { get; set; }
        public Dictionary<string, int> IncidentsByType { get; set; } = new();
        public Dictionary<string, int> IncidentsByTier { get; set; } = new();
        public decimal TotalAmountAffected { get; set; }
        public bool RepeatPatternDetected { get; set; }
        public string PatternDescription { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public bool AutoEscalationTriggered { get; set; }
    }

    public class HumanGateResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime AcknowledgedAt { get; set; }
        public string AcknowledgedBy { get; set; } = string.Empty;
        public string EscalationTier { get; set; } = string.Empty;
    }

    #endregion
}

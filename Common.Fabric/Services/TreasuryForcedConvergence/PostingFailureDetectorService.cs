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

namespace Common.Fabric.Services.TreasuryForcedConvergence
{
    /// <summary>
    /// POSTING FAILURE DETECTOR SERVICE
    /// Version: 7.7.7
    /// 
    /// Implements SLA engine with per-bank overrides:
    /// - T+2h: Ops alert
    /// - T+6h: Treasury reconciliation notice
    /// - T+24h: Compliance exposure memo
    /// - T+36h: Regulator-ready dossier generated (PDF + JSON)
    /// - T+48h: Forced withdrawal / counter-routing / exit
    /// 
    /// Rules:
    /// - No human approvals required for escalation
    /// - Escalation continues even if partial posting occurs
    /// - Timers vary per bank (configurable overrides)
    /// </summary>
    public interface IPostingFailureDetectorService
    {
        Task<PostingFailureDetectionResult> DetectFailuresAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<PostingFailureEscalationResult> EscalateAsync(
            string koreId,
            CancellationToken ct = default);

        Task<PostingFailureRecord> GetFailureRecordAsync(
            string koreId,
            CancellationToken ct = default);

        Task<List<PostingFailureRecord>> GetActiveFailuresAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<PostingFailureRecord>> GetFailuresByEscalationTierAsync(
            EscalationTier tier,
            int limit = 100,
            CancellationToken ct = default);

        Task<PostingFailureMonitorResult> MonitorSlaComplianceAsync(
            CancellationToken ct = default);

        Task<BankEscalationConfiguration> GetBankEscalationConfigurationAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<PostingFailureBatchResult> ProcessBatchEscalationsAsync(
            List<string> koreIds,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Escalation tiers for posting failures
    /// </summary>
    public enum EscalationTier
    {
        NONE = 0,
        OPS_ALERT = 1,           // T+2h
        TREASURY_NOTICE = 2,     // T+6h
        COMPLIANCE_MEMO = 3,     // T+24h
        REGULATOR_DOSSIER = 4,   // T+36h
        FORCED_EXIT = 5          // T+48h
    }

    public class PostingFailureDetectorService : IPostingFailureDetectorService
    {
        private readonly ILogger<PostingFailureDetectorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly ILedgerStateMachineService _ledgerStateMachine;

        private static readonly ConcurrentDictionary<string, PostingFailureRecord> _failuresByKoreId = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT = "sovereign";

        private static readonly Dictionary<string, BankEscalationConfiguration> _bankEscalationConfigs = new()
        {
            // FNB (ZA) - Aggressive: T+6h early escalation, withdrawal prep
            { "FIABORNJXXX", new BankEscalationConfiguration
            {
                BankSwift = "FIABORNJXXX",
                BankName = "First National Bank (FNB)",
                Country = "ZA",
                EscalationProfile = "AGGRESSIVE",
                OpsAlertHours = 2,
                TreasuryNoticeHours = 6,
                ComplianceMemoHours = 12,
                RegulatorDossierHours = 18,
                ForcedExitHours = 24,
                EarlyWithdrawalPrepHours = 6,
                DivergenceEmphasis = "HOGAN_SOFT_LOCK_SUSPENSE_TRAP",
                DossierType = "SARB_FSCA_PACK",
                PreferredExitRoutes = new[] { "RTGS_ABSA", "RTGS_STANDARD", "RTGS_OTHER_TREASURY" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // ABSA (ZA) - Medium: T+24h compliance memo
            { "ABSABORNJXXX", new BankEscalationConfiguration
            {
                BankSwift = "ABSABORNJXXX",
                BankName = "ABSA Bank",
                Country = "ZA",
                EscalationProfile = "MEDIUM",
                OpsAlertHours = 2,
                TreasuryNoticeHours = 6,
                ComplianceMemoHours = 24,
                RegulatorDossierHours = 36,
                ForcedExitHours = 48,
                EarlyWithdrawalPrepHours = 24,
                DivergenceEmphasis = "COMPLIANCE_LATENCY_PATTERN",
                DossierType = "NOSTRO_VOSTRO_COMPLIANCE_TRAIL",
                PreferredExitRoutes = new[] { "RTGS", "TREASURY_TO_TREASURY" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // Capitec (ZA) - Very Aggressive: T+2h ops + withdrawal readiness
            { "CABORNJXXX", new BankEscalationConfiguration
            {
                BankSwift = "CABORNJXXX",
                BankName = "Capitec Bank",
                Country = "ZA",
                EscalationProfile = "VERY_AGGRESSIVE",
                OpsAlertHours = 1,
                TreasuryNoticeHours = 2,
                ComplianceMemoHours = 6,
                RegulatorDossierHours = 12,
                ForcedExitHours = 18,
                EarlyWithdrawalPrepHours = 2,
                DivergenceEmphasis = "RETAIL_MASKING_VISIBILITY_DELAY",
                DossierType = "POSTING_VS_CHANNEL_VISIBILITY_MISMATCH",
                PreferredExitRoutes = new[] { "RTGS_IMMEDIATE" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // Deutsche (DE) - Medium-High: T+24h treasury ops escalation
            { "DEUTDEFFXXX", new BankEscalationConfiguration
            {
                BankSwift = "DEUTDEFFXXX",
                BankName = "Deutsche Bank",
                Country = "DE",
                EscalationProfile = "MEDIUM_HIGH",
                OpsAlertHours = 2,
                TreasuryNoticeHours = 6,
                ComplianceMemoHours = 24,
                RegulatorDossierHours = 36,
                ForcedExitHours = 48,
                EarlyWithdrawalPrepHours = 24,
                DivergenceEmphasis = "TARGET2_CLEAN_VISIBILITY_LAG",
                DossierType = "TARGET2_PROOF_INTERNAL_POSTING_SLA",
                PreferredExitRoutes = new[] { "ABN_ECB_CORRIDOR", "TARGET2" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // ABN AMRO (NL) - Higher Tolerance: T+24h internal escalation
            { "ABNANL2AXXX", new BankEscalationConfiguration
            {
                BankSwift = "ABNANL2AXXX",
                BankName = "ABN AMRO Bank",
                Country = "NL",
                EscalationProfile = "HIGHER_TOLERANCE",
                OpsAlertHours = 4,
                TreasuryNoticeHours = 12,
                ComplianceMemoHours = 24,
                RegulatorDossierHours = 48,
                ForcedExitHours = 72,
                EarlyWithdrawalPrepHours = 24,
                DivergenceEmphasis = "MANAGEMENT_APPROVAL_DRAG",
                DossierType = "TREASURY_CONFIRMATION_OPS_QUEUE",
                PreferredExitRoutes = new[] { "DEUTSCHE_ECB_TARGET2", "TARGET2" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // JPM (US) - Medium: T+6h treasury escalation
            { "CHABORNJXXX", new BankEscalationConfiguration
            {
                BankSwift = "CHABORNJXXX",
                BankName = "JPMorgan Chase",
                Country = "US",
                EscalationProfile = "MEDIUM",
                OpsAlertHours = 2,
                TreasuryNoticeHours = 6,
                ComplianceMemoHours = 18,
                RegulatorDossierHours = 30,
                ForcedExitHours = 42,
                EarlyWithdrawalPrepHours = 6,
                DivergenceEmphasis = "DIRECTION_CHANNELS_OPS_GATING",
                DossierType = "FEDWIRE_IMAD_OMAD_ENFORCEMENT",
                PreferredExitRoutes = new[] { "CITI_FEDWIRE", "BNY_FEDWIRE" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }},
            // Citi (US) - Medium: T+24h legal+compliance readiness
            { "CITIUS33XXX", new BankEscalationConfiguration
            {
                BankSwift = "CITIUS33XXX",
                BankName = "Citibank",
                Country = "US",
                EscalationProfile = "MEDIUM",
                OpsAlertHours = 2,
                TreasuryNoticeHours = 6,
                ComplianceMemoHours = 24,
                RegulatorDossierHours = 36,
                ForcedExitHours = 48,
                EarlyWithdrawalPrepHours = 24,
                DivergenceEmphasis = "TRUST_IOLTA_LIMBO_RISK",
                DossierType = "TRUST_ACCOUNTING_EXPOSURE_POSTING_DUTY",
                PreferredExitRoutes = new[] { "JPM_FEDWIRE_DIRECT" },
                AutoEscalate = true,
                RequiresHumanGate = false
            }}
        };

        private static readonly BankEscalationConfiguration _defaultEscalationConfig = new()
        {
            BankSwift = "DEFAULT",
            BankName = "Default Configuration",
            Country = "XX",
            EscalationProfile = "STANDARD",
            OpsAlertHours = 2,
            TreasuryNoticeHours = 6,
            ComplianceMemoHours = 24,
            RegulatorDossierHours = 36,
            ForcedExitHours = 48,
            EarlyWithdrawalPrepHours = 24,
            DivergenceEmphasis = "STANDARD_DIVERGENCE",
            DossierType = "STANDARD_PACK",
            PreferredExitRoutes = new[] { "RTGS", "SWIFT" },
            AutoEscalate = true,
            RequiresHumanGate = false
        };

        public PostingFailureDetectorService(
            ILogger<PostingFailureDetectorService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            ILedgerStateMachineService ledgerStateMachine)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _ledgerStateMachine = ledgerStateMachine;
        }

        public async Task<PostingFailureDetectionResult> DetectFailuresAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            var result = new PostingFailureDetectionResult
            {
                DetectedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "POSTING_FAILURE_DETECTOR: Scanning for posting failures (limit: {Limit})",
                    limit);

                var slaBreachedRecords = await _ledgerStateMachine.GetSlaBreachedRecordsAsync(limit, ct);
                var divergentRecords = await _ledgerStateMachine.GetDivergentRecordsAsync(null, limit, ct);

                var allRecords = slaBreachedRecords
                    .Union(divergentRecords, new LedgerStateRecordComparer())
                    .ToList();

                var detectedFailures = new List<PostingFailureRecord>();

                foreach (var stateRecord in allRecords)
                {
                    if (_failuresByKoreId.ContainsKey(stateRecord.KoreId))
                    {
                        continue;
                    }

                    var bankConfig = GetBankEscalationConfigurationInternal(stateRecord.BankSwift);
                    var now = DateTime.UtcNow;

                    var failureRecord = new PostingFailureRecord
                    {
                        Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                        KoreId = stateRecord.KoreId,
                        Uetr = stateRecord.Uetr,
                        BankSwift = stateRecord.BankSwift,
                        BankName = stateRecord.BankName,
                        CurrentLedgerState = stateRecord.CurrentState,
                        Amount = stateRecord.Amount,
                        Currency = stateRecord.Currency,
                        SettledAt = stateRecord.SettledAt,
                        ExpectedPostingDeadline = stateRecord.SettledToPostedSlaDeadline,
                        CurrentEscalationTier = EscalationTier.NONE,
                        EscalationProfile = bankConfig.EscalationProfile,
                        DivergenceType = stateRecord.DivergenceType,
                        DivergenceClassification = stateRecord.DivergenceClassification,
                        IsActive = true,
                        DetectedAt = now,
                        CreatedAt = now,
                        EscalationHistory = new List<EscalationHistoryEntry>()
                    };

                    CalculateEscalationDeadlines(failureRecord, bankConfig, stateRecord.SettledAt ?? now);

                    _failuresByKoreId[stateRecord.KoreId] = failureRecord;
                    detectedFailures.Add(failureRecord);

                    await _auditTrail.LogAsync("PostingFailureDetector.FailureDetected", new
                    {
                        failureRecord.Id,
                        failureRecord.KoreId,
                        failureRecord.BankSwift,
                        failureRecord.Amount,
                        failureRecord.Currency,
                        failureRecord.DivergenceType,
                        failureRecord.DetectedAt
                    });

                    await _messageBus.PublishAsync("posting-failure-events", new
                    {
                        EventType = "POSTING_FAILURE_DETECTED",
                        failureRecord.Id,
                        failureRecord.KoreId,
                        failureRecord.Uetr,
                        failureRecord.BankSwift,
                        failureRecord.Amount,
                        failureRecord.Currency,
                        failureRecord.DivergenceType,
                        Timestamp = now
                    });
                }

                result.Success = true;
                result.DetectedFailures = detectedFailures;
                result.TotalDetected = detectedFailures.Count;
                result.TotalActive = _failuresByKoreId.Values.Count(f => f.IsActive);

                _logger.LogInformation(
                    "POSTING_FAILURE_DETECTOR: Detected {Count} new posting failures. Total active: {TotalActive}",
                    detectedFailures.Count, result.TotalActive);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "POSTING_FAILURE_DETECTOR: Failed to detect posting failures");

                result.ErrorCode = "DETECTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<PostingFailureEscalationResult> EscalateAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new PostingFailureEscalationResult
            {
                KoreId = koreId,
                EscalatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "POSTING_FAILURE_DETECTOR: Escalating failure for KoreId {KoreId}",
                    koreId);

                var processingLock = _processingLocks.GetOrAdd(koreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another escalation is in progress for this KoreId";
                    return result;
                }

                try
                {
                    if (!_failuresByKoreId.TryGetValue(koreId, out var failureRecord))
                    {
                        result.ErrorCode = "NOT_FOUND";
                        result.ErrorMessage = $"No posting failure record found for KoreId {koreId}";
                        return result;
                    }

                    if (!failureRecord.IsActive)
                    {
                        result.ErrorCode = "INACTIVE";
                        result.ErrorMessage = $"Posting failure for KoreId {koreId} is no longer active";
                        return result;
                    }

                    var bankConfig = GetBankEscalationConfigurationInternal(failureRecord.BankSwift);
                    var now = DateTime.UtcNow;
                    var previousTier = failureRecord.CurrentEscalationTier;

                    var nextTier = DetermineNextEscalationTier(failureRecord, now);

                    if (nextTier == previousTier)
                    {
                        result.Success = true;
                        result.PreviousTier = previousTier;
                        result.NewTier = nextTier;
                        result.EscalationOccurred = false;
                        result.FailureRecord = failureRecord;
                        return result;
                    }

                    var lickSignature = await GenerateLickSignatureAsync(koreId, nextTier, now, ct);

                    failureRecord.CurrentEscalationTier = nextTier;
                    failureRecord.LastEscalatedAt = now;
                    failureRecord.UpdatedAt = now;

                    var historyEntry = new EscalationHistoryEntry
                    {
                        Tier = nextTier,
                        Timestamp = now,
                        LickSignature = lickSignature,
                        Reason = $"SLA breach detected - escalating from {previousTier} to {nextTier}",
                        AutoEscalated = true
                    };

                    failureRecord.EscalationHistory.Add(historyEntry);

                    var actions = await ExecuteEscalationActionsAsync(failureRecord, nextTier, bankConfig, ct);
                    historyEntry.ActionsExecuted = actions;

                    await _auditTrail.LogAsync("PostingFailureDetector.Escalated", new
                    {
                        failureRecord.Id,
                        failureRecord.KoreId,
                        failureRecord.BankSwift,
                        PreviousTier = previousTier.ToString(),
                        NewTier = nextTier.ToString(),
                        lickSignature,
                        actions
                    });

                    await _messageBus.PublishAsync("posting-failure-events", new
                    {
                        EventType = "POSTING_FAILURE_ESCALATED",
                        failureRecord.Id,
                        failureRecord.KoreId,
                        failureRecord.Uetr,
                        failureRecord.BankSwift,
                        PreviousTier = previousTier.ToString(),
                        NewTier = nextTier.ToString(),
                        Actions = actions,
                        Timestamp = now
                    });

                    result.Success = true;
                    result.PreviousTier = previousTier;
                    result.NewTier = nextTier;
                    result.EscalationOccurred = true;
                    result.ActionsExecuted = actions;
                    result.LickSignature = lickSignature;
                    result.FailureRecord = failureRecord;

                    _logger.LogInformation(
                        "POSTING_FAILURE_DETECTOR: Escalated {KoreId} from {PreviousTier} to {NewTier}",
                        koreId, previousTier, nextTier);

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
                    "POSTING_FAILURE_DETECTOR: Failed to escalate {KoreId}",
                    koreId);

                result.ErrorCode = "ESCALATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<PostingFailureRecord> GetFailureRecordAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _failuresByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<List<PostingFailureRecord>> GetActiveFailuresAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _failuresByKoreId.Values.Where(f => f.IsActive);

            if (!string.IsNullOrEmpty(bankSwift))
            {
                query = query.Where(f => f.BankSwift == bankSwift);
            }

            return query
                .OrderBy(f => f.DetectedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<List<PostingFailureRecord>> GetFailuresByEscalationTierAsync(
            EscalationTier tier,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return _failuresByKoreId.Values
                .Where(f => f.IsActive && f.CurrentEscalationTier == tier)
                .OrderBy(f => f.DetectedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<PostingFailureMonitorResult> MonitorSlaComplianceAsync(
            CancellationToken ct = default)
        {
            var result = new PostingFailureMonitorResult
            {
                MonitoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "POSTING_FAILURE_DETECTOR: Running SLA compliance monitor");

                var detectionResult = await DetectFailuresAsync(1000, ct);

                var escalationResults = new List<PostingFailureEscalationResult>();
                var activeFailures = _failuresByKoreId.Values.Where(f => f.IsActive).ToList();

                foreach (var failure in activeFailures)
                {
                    var escalationResult = await EscalateAsync(failure.KoreId, ct);
                    if (escalationResult.EscalationOccurred)
                    {
                        escalationResults.Add(escalationResult);
                    }
                }

                result.Success = true;
                result.TotalActive = activeFailures.Count;
                result.NewlyDetected = detectionResult.TotalDetected;
                result.EscalationsTriggered = escalationResults.Count;
                result.EscalationResults = escalationResults;

                result.TierBreakdown = new Dictionary<EscalationTier, int>
                {
                    { EscalationTier.NONE, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.NONE) },
                    { EscalationTier.OPS_ALERT, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.OPS_ALERT) },
                    { EscalationTier.TREASURY_NOTICE, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.TREASURY_NOTICE) },
                    { EscalationTier.COMPLIANCE_MEMO, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.COMPLIANCE_MEMO) },
                    { EscalationTier.REGULATOR_DOSSIER, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.REGULATOR_DOSSIER) },
                    { EscalationTier.FORCED_EXIT, activeFailures.Count(f => f.CurrentEscalationTier == EscalationTier.FORCED_EXIT) }
                };

                _logger.LogInformation(
                    "POSTING_FAILURE_DETECTOR: Monitor complete. Active: {Active}, New: {New}, Escalations: {Escalations}",
                    result.TotalActive, result.NewlyDetected, result.EscalationsTriggered);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "POSTING_FAILURE_DETECTOR: Monitor failed");

                result.ErrorCode = "MONITOR_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankEscalationConfiguration> GetBankEscalationConfigurationAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return GetBankEscalationConfigurationInternal(bankSwift);
        }

        public async Task<PostingFailureBatchResult> ProcessBatchEscalationsAsync(
            List<string> koreIds,
            CancellationToken ct = default)
        {
            var result = new PostingFailureBatchResult
            {
                ProcessedAt = DateTime.UtcNow,
                TotalRequests = koreIds.Count
            };

            var results = new List<PostingFailureEscalationResult>();

            foreach (var koreId in koreIds)
            {
                try
                {
                    var escalationResult = await EscalateAsync(koreId, ct);
                    results.Add(escalationResult);

                    if (escalationResult.Success)
                    {
                        result.SuccessCount++;
                        if (escalationResult.EscalationOccurred)
                        {
                            result.EscalationsTriggered++;
                        }
                    }
                    else
                    {
                        result.FailureCount++;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "POSTING_FAILURE_DETECTOR: Batch escalation failed for {KoreId}",
                        koreId);
                    result.FailureCount++;
                }
            }

            result.Results = results;
            result.Success = result.FailureCount == 0;

            return result;
        }

        private BankEscalationConfiguration GetBankEscalationConfigurationInternal(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift))
            {
                return _defaultEscalationConfig;
            }

            return _bankEscalationConfigs.TryGetValue(bankSwift, out var config) ? config : _defaultEscalationConfig;
        }

        private void CalculateEscalationDeadlines(
            PostingFailureRecord record,
            BankEscalationConfiguration config,
            DateTime baseTime)
        {
            record.OpsAlertDeadline = baseTime.AddHours(config.OpsAlertHours);
            record.TreasuryNoticeDeadline = baseTime.AddHours(config.TreasuryNoticeHours);
            record.ComplianceMemoDeadline = baseTime.AddHours(config.ComplianceMemoHours);
            record.RegulatorDossierDeadline = baseTime.AddHours(config.RegulatorDossierHours);
            record.ForcedExitDeadline = baseTime.AddHours(config.ForcedExitHours);
            record.EarlyWithdrawalPrepDeadline = baseTime.AddHours(config.EarlyWithdrawalPrepHours);
        }

        private EscalationTier DetermineNextEscalationTier(PostingFailureRecord record, DateTime now)
        {
            if (record.ForcedExitDeadline.HasValue && now >= record.ForcedExitDeadline.Value)
            {
                return EscalationTier.FORCED_EXIT;
            }

            if (record.RegulatorDossierDeadline.HasValue && now >= record.RegulatorDossierDeadline.Value)
            {
                return EscalationTier.REGULATOR_DOSSIER;
            }

            if (record.ComplianceMemoDeadline.HasValue && now >= record.ComplianceMemoDeadline.Value)
            {
                return EscalationTier.COMPLIANCE_MEMO;
            }

            if (record.TreasuryNoticeDeadline.HasValue && now >= record.TreasuryNoticeDeadline.Value)
            {
                return EscalationTier.TREASURY_NOTICE;
            }

            if (record.OpsAlertDeadline.HasValue && now >= record.OpsAlertDeadline.Value)
            {
                return EscalationTier.OPS_ALERT;
            }

            return record.CurrentEscalationTier;
        }

        private async Task<List<string>> ExecuteEscalationActionsAsync(
            PostingFailureRecord record,
            EscalationTier tier,
            BankEscalationConfiguration config,
            CancellationToken ct)
        {
            var actions = new List<string>();

            switch (tier)
            {
                case EscalationTier.OPS_ALERT:
                    actions.Add("OPS_ALERT_SENT");
                    await _messageBus.PublishAsync("ops-alerts", new
                    {
                        AlertType = "POSTING_FAILURE_OPS_ALERT",
                        record.KoreId,
                        record.BankSwift,
                        record.Amount,
                        record.Currency,
                        record.DivergenceType,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case EscalationTier.TREASURY_NOTICE:
                    actions.Add("TREASURY_RECONCILIATION_NOTICE_SENT");
                    await _messageBus.PublishAsync("treasury-notices", new
                    {
                        NoticeType = "POSTING_FAILURE_TREASURY_NOTICE",
                        record.KoreId,
                        record.BankSwift,
                        record.Amount,
                        record.Currency,
                        record.DivergenceType,
                        DivergenceEmphasis = config.DivergenceEmphasis,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case EscalationTier.COMPLIANCE_MEMO:
                    actions.Add("COMPLIANCE_EXPOSURE_MEMO_GENERATED");
                    await _messageBus.PublishAsync("compliance-memos", new
                    {
                        MemoType = "POSTING_FAILURE_COMPLIANCE_MEMO",
                        record.KoreId,
                        record.BankSwift,
                        record.Amount,
                        record.Currency,
                        record.DivergenceType,
                        DivergenceClassification = record.DivergenceClassification,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case EscalationTier.REGULATOR_DOSSIER:
                    actions.Add("REGULATOR_DOSSIER_GENERATED");
                    record.RegulatorDossierGenerated = true;
                    record.RegulatorDossierGeneratedAt = DateTime.UtcNow;
                    await _messageBus.PublishAsync("regulator-dossiers", new
                    {
                        DossierType = config.DossierType,
                        record.KoreId,
                        record.BankSwift,
                        record.Amount,
                        record.Currency,
                        record.DivergenceType,
                        record.DivergenceClassification,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case EscalationTier.FORCED_EXIT:
                    actions.Add("FORCED_WITHDRAWAL_INITIATED");
                    actions.Add("COUNTER_ROUTING_PREPARED");
                    record.ForcedExitInitiated = true;
                    record.ForcedExitInitiatedAt = DateTime.UtcNow;
                    record.PreferredExitRoutes = config.PreferredExitRoutes;
                    await _messageBus.PublishAsync("forced-exits", new
                    {
                        ExitType = "POSTING_FAILURE_FORCED_EXIT",
                        record.KoreId,
                        record.BankSwift,
                        record.Amount,
                        record.Currency,
                        PreferredRoutes = config.PreferredExitRoutes,
                        Timestamp = DateTime.UtcNow
                    });
                    break;
            }

            return actions;
        }

        private Task<string> GenerateLickSignatureAsync(
            string koreId,
            EscalationTier tier,
            DateTime timestamp,
            CancellationToken ct)
        {
            var payload = $"{koreId}|{tier}|{timestamp:O}";
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payload, ts);
            return Task.FromResult(signature); // Production: sync result wrapped
        }
    }

    internal class LedgerStateRecordComparer : IEqualityComparer<LedgerStateRecord>
    {
        public bool Equals(LedgerStateRecord? x, LedgerStateRecord? y)
        {
            if (x == null || y == null) return false;
            return x.KoreId == y.KoreId;
        }

        public int GetHashCode(LedgerStateRecord obj)
        {
            return obj.KoreId?.GetHashCode() ?? 0;
        }
    }

    #region Models

    public class BankEscalationConfiguration
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string EscalationProfile { get; set; } = string.Empty;
        public double OpsAlertHours { get; set; }
        public double TreasuryNoticeHours { get; set; }
        public double ComplianceMemoHours { get; set; }
        public double RegulatorDossierHours { get; set; }
        public double ForcedExitHours { get; set; }
        public double EarlyWithdrawalPrepHours { get; set; }
        public string DivergenceEmphasis { get; set; } = string.Empty;
        public string DossierType { get; set; } = string.Empty;
        public string[] PreferredExitRoutes { get; set; } = Array.Empty<string>();
        public bool AutoEscalate { get; set; }
        public bool RequiresHumanGate { get; set; }
    }

    public class PostingFailureRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public LedgerState CurrentLedgerState { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? SettledAt { get; set; }
        public DateTime? ExpectedPostingDeadline { get; set; }
        public EscalationTier CurrentEscalationTier { get; set; }
        public string? EscalationProfile { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceClassification { get; set; }

        public DateTime? OpsAlertDeadline { get; set; }
        public DateTime? TreasuryNoticeDeadline { get; set; }
        public DateTime? ComplianceMemoDeadline { get; set; }
        public DateTime? RegulatorDossierDeadline { get; set; }
        public DateTime? ForcedExitDeadline { get; set; }
        public DateTime? EarlyWithdrawalPrepDeadline { get; set; }

        public bool RegulatorDossierGenerated { get; set; }
        public DateTime? RegulatorDossierGeneratedAt { get; set; }
        public bool ForcedExitInitiated { get; set; }
        public DateTime? ForcedExitInitiatedAt { get; set; }
        public string[]? PreferredExitRoutes { get; set; }

        public bool IsActive { get; set; }
        public DateTime DetectedAt { get; set; }
        public DateTime? LastEscalatedAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }

        public List<EscalationHistoryEntry> EscalationHistory { get; set; } = new();
    }

    public class EscalationHistoryEntry
    {
        public EscalationTier Tier { get; set; }
        public DateTime Timestamp { get; set; }
        public string? LickSignature { get; set; }
        public string? Reason { get; set; }
        public bool AutoEscalated { get; set; }
        public List<string>? ActionsExecuted { get; set; }
    }

    public class PostingFailureDetectionResult
    {
        public DateTime DetectedAt { get; set; }
        public bool Success { get; set; }
        public List<PostingFailureRecord>? DetectedFailures { get; set; }
        public int TotalDetected { get; set; }
        public int TotalActive { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class PostingFailureEscalationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public bool Success { get; set; }
        public EscalationTier PreviousTier { get; set; }
        public EscalationTier NewTier { get; set; }
        public bool EscalationOccurred { get; set; }
        public List<string>? ActionsExecuted { get; set; }
        public string? LickSignature { get; set; }
        public PostingFailureRecord? FailureRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class PostingFailureMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalActive { get; set; }
        public int NewlyDetected { get; set; }
        public int EscalationsTriggered { get; set; }
        public Dictionary<EscalationTier, int>? TierBreakdown { get; set; }
        public List<PostingFailureEscalationResult>? EscalationResults { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class PostingFailureBatchResult
    {
        public DateTime ProcessedAt { get; set; }
        public bool Success { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int EscalationsTriggered { get; set; }
        public List<PostingFailureEscalationResult>? Results { get; set; }
    }

    #endregion
}

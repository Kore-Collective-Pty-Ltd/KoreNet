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
using System.Security.Cryptography;

namespace Common.Fabric.Services.LedgerAssertion
{
    /// <summary>
    /// SHADOW_LEDGER_MAPPING Service
    /// Version: 7.7.7
    /// 
    /// Detects and maps internal bank ledger suppression or impairment:
    /// - Suspense accounts
    /// - AML holding buffers
    /// - Internal clearing ledgers
    /// - Nostro/Vostro mirrors
    /// - "Pending / Server / Batch" states
    /// 
    /// Output: LedgerImpairmentType, ImpairmentDuration, LiabilityClockStart
    /// </summary>
    public interface IShadowLedgerMappingService
    {
        Task<ShadowLedgerDetectionResult> DetectShadowLedgerAsync(
            ShadowLedgerDetectionRequest request,
            CancellationToken ct = default);

        Task<ShadowLedgerMappingRecord> GetMappingByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        Task<List<ShadowLedgerMappingRecord>> GetMappingsByBankAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<ShadowLedgerMappingRecord>> GetActiveImpairmentsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<ShadowLedgerUpdateResult> UpdateMappingStatusAsync(
            string koreId,
            string newStatus,
            string reason,
            CancellationToken ct = default);

        Task<ShadowLedgerAnalysisResult> AnalyzeBankPatternAsync(
            string bankSwift,
            DateTime fromDate,
            DateTime toDate,
            CancellationToken ct = default);

        Task<ShadowLedgerEscalationResult> EscalateImpairmentAsync(
            string koreId,
            string escalationTier,
            string reason,
            CancellationToken ct = default);

        Task<List<ShadowLedgerMappingRecord>> GetSlaBreachedMappingsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<ShadowLedgerBatchResult> ProcessBatchDetectionAsync(
            List<ShadowLedgerDetectionRequest> requests,
            CancellationToken ct = default);
    }

    public class ShadowLedgerMappingService : IShadowLedgerMappingService
    {
        private readonly ILogger<ShadowLedgerMappingService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        private static readonly ConcurrentDictionary<string, ShadowLedgerMappingRecord> _mappingsByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<string>> _mappingsByBank = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private static readonly Dictionary<string, ShadowLedgerPattern> _knownPatterns = new()
        {
            { "SUSPENSE", new ShadowLedgerPattern { Type = "SUSPENSE", Description = "Suspense account holding", SlaHours = 24, SeverityLevel = 3 } },
            { "AML_HOLD", new ShadowLedgerPattern { Type = "AML_HOLD", Description = "AML compliance holding buffer", SlaHours = 72, SeverityLevel = 4 } },
            { "INTERNAL_CLEARING", new ShadowLedgerPattern { Type = "INTERNAL_CLEARING", Description = "Internal clearing ledger", SlaHours = 4, SeverityLevel = 2 } },
            { "NOSTRO_MIRROR", new ShadowLedgerPattern { Type = "NOSTRO_MIRROR", Description = "Nostro account mirror", SlaHours = 24, SeverityLevel = 3 } },
            { "VOSTRO_MIRROR", new ShadowLedgerPattern { Type = "VOSTRO_MIRROR", Description = "Vostro account mirror", SlaHours = 24, SeverityLevel = 3 } },
            { "PENDING_BATCH", new ShadowLedgerPattern { Type = "PENDING_BATCH", Description = "Pending batch processing", SlaHours = 8, SeverityLevel = 2 } },
            { "SERVER_QUEUE", new ShadowLedgerPattern { Type = "SERVER_QUEUE", Description = "Server processing queue", SlaHours = 4, SeverityLevel = 2 } },
            { "COMPLIANCE_REVIEW", new ShadowLedgerPattern { Type = "COMPLIANCE_REVIEW", Description = "Compliance review hold", SlaHours = 48, SeverityLevel = 4 } },
            { "FRAUD_INVESTIGATION", new ShadowLedgerPattern { Type = "FRAUD_INVESTIGATION", Description = "Fraud investigation hold", SlaHours = 168, SeverityLevel = 5 } },
            { "SANCTIONS_SCREENING", new ShadowLedgerPattern { Type = "SANCTIONS_SCREENING", Description = "Sanctions screening hold", SlaHours = 24, SeverityLevel = 4 } },
            { "BALANCE_SUPPRESSION", new ShadowLedgerPattern { Type = "BALANCE_SUPPRESSION", Description = "Balance visibility suppression", SlaHours = 4, SeverityLevel = 5 } },
            { "HIDDEN_WITHDRAWAL", new ShadowLedgerPattern { Type = "HIDDEN_WITHDRAWAL", Description = "Hidden withdrawal detected", SlaHours = 1, SeverityLevel = 5 } },
            { "UNAUTHORIZED_DRAW", new ShadowLedgerPattern { Type = "UNAUTHORIZED_DRAW", Description = "Unauthorized credit line draw", SlaHours = 1, SeverityLevel = 5 } },
            { "LEDGER_RECLASSIFICATION", new ShadowLedgerPattern { Type = "LEDGER_RECLASSIFICATION", Description = "Ledger reclassification", SlaHours = 24, SeverityLevel = 4 } },
            { "UNKNOWN", new ShadowLedgerPattern { Type = "UNKNOWN", Description = "Unknown impairment type", SlaHours = 24, SeverityLevel = 3 } }
        };

        public ShadowLedgerMappingService(
            ILogger<ShadowLedgerMappingService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }

        public async Task<ShadowLedgerDetectionResult> DetectShadowLedgerAsync(
            ShadowLedgerDetectionRequest request,
            CancellationToken ct = default)
        {
            var mappingId = new Guid(RandomNumberGenerator.GetBytes(16));
            var result = new ShadowLedgerDetectionResult
            {
                MappingId = mappingId,
                KoreId = request.KoreId,
                DetectedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SHADOW_LEDGER_MAPPING: Detecting shadow ledger for KoreId {KoreId}",
                    request.KoreId);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another detection is in progress for this KoreId";
                    return result;
                }

                try
                {
                    var detectedType = DetectImpairmentType(request);
                    var pattern = _knownPatterns.GetValueOrDefault(detectedType, _knownPatterns["UNKNOWN"]);

                    var mappingRecord = new ShadowLedgerMappingRecord
                    {
                        Id = mappingId,
                        LedgerTruthEventId = request.LedgerTruthEventId,
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        ImpairmentType = detectedType,
                        ImpairmentDescription = pattern.Description,
                        ImpairmentSeverity = pattern.SeverityLevel,
                        ShadowAccountNumber = request.ShadowAccountNumber,
                        ShadowAccountType = request.ShadowAccountType,
                        ShadowAccountName = request.ShadowAccountName,
                        OriginalAccountNumber = request.OriginalAccountNumber,
                        OriginalAccountType = request.OriginalAccountType,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        DetectedAt = DateTime.UtcNow,
                        LiabilityClockStart = DateTime.UtcNow,
                        SlaDeadline = DateTime.UtcNow.AddHours(pattern.SlaHours),
                        SlaHours = pattern.SlaHours,
                        SlaBreached = false,
                        MappingStatus = "DETECTED",
                        EscalationTier = "OBSERVATION",
                        EscalationLevel = 0,
                        DetectionMethod = request.DetectionMethod ?? "AUTOMATIC",
                        DetectionSource = request.DetectionSource ?? "LEDGER_TRUTH",
                        RawDataJson = request.RawData,
                        MetadataJson = JsonSerializer.Serialize(request.Metadata),
                        CreatedAt = DateTime.UtcNow,
                        CreatedBy = request.DetectedBy ?? "system"
                    };

                    if (request.BalanceBeforeImpairment.HasValue && request.BalanceAfterImpairment.HasValue)
                    {
                        mappingRecord.BalanceBeforeImpairment = request.BalanceBeforeImpairment.Value;
                        mappingRecord.BalanceAfterImpairment = request.BalanceAfterImpairment.Value;
                        mappingRecord.BalanceDifference = request.BalanceBeforeImpairment.Value - request.BalanceAfterImpairment.Value;
                    }

                    _mappingsByKoreId[request.KoreId] = mappingRecord;

                    if (!_mappingsByBank.ContainsKey(request.BankSwift))
                    {
                        _mappingsByBank[request.BankSwift] = new List<string>();
                    }
                    if (!_mappingsByBank[request.BankSwift].Contains(request.KoreId))
                    {
                        _mappingsByBank[request.BankSwift].Add(request.KoreId);
                    }

                    await _auditTrail.LogAsync("ShadowLedgerMapping.Detected", new
                    {
                        mappingId,
                        request.KoreId,
                        detectedType,
                        mappingRecord.ImpairmentSeverity,
                        mappingRecord.BankSwift,
                        mappingRecord.Amount,
                        mappingRecord.Currency,
                        mappingRecord.LiabilityClockStart,
                        mappingRecord.SlaDeadline
                    });

                    await _messageBus.PublishAsync("shadow-ledger-events", new
                    {
                        EventType = "SHADOW_LEDGER_DETECTED",
                        mappingRecord.Id,
                        mappingRecord.KoreId,
                        mappingRecord.ImpairmentType,
                        mappingRecord.ImpairmentSeverity,
                        mappingRecord.BankSwift,
                        mappingRecord.Amount,
                        mappingRecord.Currency,
                        mappingRecord.LiabilityClockStart,
                        mappingRecord.SlaDeadline,
                        Timestamp = DateTime.UtcNow
                    });

                    result.Success = true;
                    result.MappingRecord = mappingRecord;
                    result.ImpairmentType = detectedType;
                    result.ImpairmentSeverity = pattern.SeverityLevel;
                    result.LiabilityClockStart = mappingRecord.LiabilityClockStart;
                    result.SlaDeadline = mappingRecord.SlaDeadline;

                    _logger.LogInformation(
                        "SHADOW_LEDGER_MAPPING: Detected {ImpairmentType} for KoreId {KoreId}. Severity: {Severity}, SLA: {SlaHours}h",
                        detectedType, request.KoreId, pattern.SeverityLevel, pattern.SlaHours);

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
                    "SHADOW_LEDGER_MAPPING: Failed to detect shadow ledger for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "DETECTION_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("ShadowLedgerMapping.DetectionFailed", new
                {
                    request.KoreId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<ShadowLedgerMappingRecord> GetMappingByKoreIdAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _mappingsByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<List<ShadowLedgerMappingRecord>> GetMappingsByBankAsync(
            string bankSwift,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (!_mappingsByBank.TryGetValue(bankSwift, out var koreIds))
            {
                return new List<ShadowLedgerMappingRecord>(); // Production: empty list return
            }

            return koreIds
                .Take(limit)
                .Select(id => _mappingsByKoreId.GetValueOrDefault(id))
                .Where(r => r != null)
                .OrderByDescending(r => r.DetectedAt)
                .ToList();
        }

        public async Task<List<ShadowLedgerMappingRecord>> GetActiveImpairmentsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return _mappingsByKoreId.Values
                .Where(r => r.MappingStatus == "DETECTED" || r.MappingStatus == "ESCALATED" || r.MappingStatus == "UNDER_INVESTIGATION")
                .OrderBy(r => r.SlaDeadline)
                .Take(limit)
                .ToList();
        }

        public async Task<ShadowLedgerUpdateResult> UpdateMappingStatusAsync(
            string koreId,
            string newStatus,
            string reason,
            CancellationToken ct = default)
        {
            var result = new ShadowLedgerUpdateResult
            {
                KoreId = koreId,
                UpdatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SHADOW_LEDGER_MAPPING: Updating status for KoreId {KoreId} to {NewStatus}",
                    koreId, newStatus);

                if (!_mappingsByKoreId.TryGetValue(koreId, out var mappingRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "MAPPING_NOT_FOUND";
                    result.ErrorMessage = $"No shadow ledger mapping found for KoreId {koreId}";
                    return result;
                }

                var previousStatus = mappingRecord.MappingStatus;
                mappingRecord.MappingStatus = newStatus;
                mappingRecord.StatusReason = reason;
                mappingRecord.UpdatedAt = DateTime.UtcNow;

                if (newStatus == "RESOLVED" && mappingRecord.LiabilityClockStart.HasValue)
                {
                    mappingRecord.ResolvedAt = DateTime.UtcNow;
                    mappingRecord.ImpairmentDurationMinutes = (int)(DateTime.UtcNow - mappingRecord.LiabilityClockStart.Value).TotalMinutes;
                }

                await _auditTrail.LogAsync("ShadowLedgerMapping.StatusUpdated", new
                {
                    koreId,
                    previousStatus,
                    newStatus,
                    reason,
                    mappingRecord.ImpairmentDurationMinutes
                });

                await _messageBus.PublishAsync("shadow-ledger-events", new
                {
                    EventType = "SHADOW_LEDGER_STATUS_UPDATED",
                    mappingRecord.Id,
                    mappingRecord.KoreId,
                    PreviousStatus = previousStatus,
                    NewStatus = newStatus,
                    Reason = reason,
                    mappingRecord.ImpairmentDurationMinutes,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousStatus = previousStatus;
                result.NewStatus = newStatus;
                result.ImpairmentDurationMinutes = mappingRecord.ImpairmentDurationMinutes;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SHADOW_LEDGER_MAPPING: Failed to update status for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "UPDATE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ShadowLedgerAnalysisResult> AnalyzeBankPatternAsync(
            string bankSwift,
            DateTime fromDate,
            DateTime toDate,
            CancellationToken ct = default)
        {
            var result = new ShadowLedgerAnalysisResult
            {
                BankSwift = bankSwift,
                FromDate = fromDate,
                ToDate = toDate,
                AnalyzedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SHADOW_LEDGER_MAPPING: Analyzing patterns for bank {BankSwift} from {FromDate} to {ToDate}",
                    bankSwift, fromDate, toDate);

                var mappings = await GetMappingsByBankAsync(bankSwift, 10000, ct);
                var filteredMappings = mappings
                    .Where(m => m.DetectedAt >= fromDate && m.DetectedAt <= toDate)
                    .ToList();

                result.TotalIncidents = filteredMappings.Count;
                result.ResolvedIncidents = filteredMappings.Count(m => m.MappingStatus == "RESOLVED");
                result.ActiveIncidents = filteredMappings.Count(m => m.MappingStatus != "RESOLVED");
                result.SlaBreachedIncidents = filteredMappings.Count(m => m.SlaBreached);

                result.IncidentsByType = filteredMappings
                    .GroupBy(m => m.ImpairmentType)
                    .ToDictionary(g => g.Key, g => g.Count());

                result.IncidentsBySeverity = filteredMappings
                    .GroupBy(m => m.ImpairmentSeverity)
                    .ToDictionary(g => g.Key, g => g.Count());

                result.TotalAmountImpaired = filteredMappings.Sum(m => m.Amount);
                result.AverageImpairmentDurationMinutes = filteredMappings
                    .Where(m => m.ImpairmentDurationMinutes.HasValue)
                    .Select(m => m.ImpairmentDurationMinutes.Value)
                    .DefaultIfEmpty(0)
                    .Average();

                result.MostCommonImpairmentType = result.IncidentsByType
                    .OrderByDescending(kvp => kvp.Value)
                    .FirstOrDefault().Key ?? "NONE";

                result.RepeatPatternDetected = filteredMappings.Count >= 3 &&
                    result.IncidentsByType.Any(kvp => kvp.Value >= 3);

                if (result.RepeatPatternDetected)
                {
                    result.PatternDescription = $"Repeat pattern detected: {result.MostCommonImpairmentType} occurred {result.IncidentsByType.GetValueOrDefault(result.MostCommonImpairmentType, 0)} times";
                    result.RecommendedAction = "ESCALATE_TO_REGULATOR";
                }
                else if (result.SlaBreachedIncidents > 0)
                {
                    result.RecommendedAction = "ISSUE_COMPLIANCE_NOTICE";
                }
                else
                {
                    result.RecommendedAction = "CONTINUE_MONITORING";
                }

                result.Success = true;

                await _auditTrail.LogAsync("ShadowLedgerMapping.PatternAnalyzed", new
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
                    "SHADOW_LEDGER_MAPPING: Failed to analyze patterns for bank {BankSwift}",
                    bankSwift);

                result.Success = false;
                result.ErrorCode = "ANALYSIS_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ShadowLedgerEscalationResult> EscalateImpairmentAsync(
            string koreId,
            string escalationTier,
            string reason,
            CancellationToken ct = default)
        {
            var result = new ShadowLedgerEscalationResult
            {
                KoreId = koreId,
                EscalatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "SHADOW_LEDGER_MAPPING: Escalating impairment for KoreId {KoreId} to tier {EscalationTier}",
                    koreId, escalationTier);

                if (!_mappingsByKoreId.TryGetValue(koreId, out var mappingRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "MAPPING_NOT_FOUND";
                    result.ErrorMessage = $"No shadow ledger mapping found for KoreId {koreId}";
                    return result;
                }

                var previousTier = mappingRecord.EscalationTier;
                var previousLevel = mappingRecord.EscalationLevel;

                mappingRecord.EscalationTier = escalationTier;
                mappingRecord.EscalationLevel = GetEscalationLevel(escalationTier);
                mappingRecord.EscalationReason = reason;
                mappingRecord.EscalatedAt = DateTime.UtcNow;
                mappingRecord.MappingStatus = "ESCALATED";
                mappingRecord.UpdatedAt = DateTime.UtcNow;

                var newSlaHours = GetEscalationSlaHours(escalationTier);
                mappingRecord.SlaDeadline = DateTime.UtcNow.AddHours(newSlaHours);
                mappingRecord.SlaHours = newSlaHours;

                if (escalationTier == "REGULATORY_READINESS")
                {
                    mappingRecord.HumanGateRequired = true;
                    mappingRecord.HumanGateActor = "bryan@korenet.cloud";
                }

                await _auditTrail.LogAsync("ShadowLedgerMapping.Escalated", new
                {
                    koreId,
                    previousTier,
                    newTier = escalationTier,
                    previousLevel,
                    newLevel = mappingRecord.EscalationLevel,
                    reason,
                    mappingRecord.HumanGateRequired
                });

                await _messageBus.PublishAsync("shadow-ledger-events", new
                {
                    EventType = "SHADOW_LEDGER_ESCALATED",
                    mappingRecord.Id,
                    mappingRecord.KoreId,
                    mappingRecord.BankSwift,
                    PreviousTier = previousTier,
                    NewTier = escalationTier,
                    Reason = reason,
                    mappingRecord.HumanGateRequired,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousTier = previousTier;
                result.NewTier = escalationTier;
                result.PreviousLevel = previousLevel;
                result.NewLevel = mappingRecord.EscalationLevel;
                result.HumanGateRequired = mappingRecord.HumanGateRequired;
                result.NewSlaDeadline = mappingRecord.SlaDeadline;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SHADOW_LEDGER_MAPPING: Failed to escalate impairment for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "ESCALATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<ShadowLedgerMappingRecord>> GetSlaBreachedMappingsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var now = DateTime.UtcNow;
            var breachedMappings = _mappingsByKoreId.Values
                .Where(r => r.SlaBreached || (r.SlaDeadline.HasValue && now > r.SlaDeadline.Value))
                .OrderBy(r => r.SlaDeadline)
                .Take(limit)
                .ToList();

            foreach (var mapping in breachedMappings.Where(m => !m.SlaBreached))
            {
                mapping.SlaBreached = true;
                mapping.UpdatedAt = now;
            }

            return breachedMappings;
        }

        public async Task<ShadowLedgerBatchResult> ProcessBatchDetectionAsync(
            List<ShadowLedgerDetectionRequest> requests,
            CancellationToken ct = default)
        {
            var result = new ShadowLedgerBatchResult
            {
                BatchId = new Guid(RandomNumberGenerator.GetBytes(16)),
                StartedAt = DateTime.UtcNow,
                TotalRequests = requests.Count,
                Results = new List<ShadowLedgerDetectionResult>()
            };

            _logger.LogInformation(
                "SHADOW_LEDGER_MAPPING: Processing batch of {Count} detection requests",
                requests.Count);

            foreach (var request in requests)
            {
                ct.ThrowIfCancellationRequested();

                var detectionResult = await DetectShadowLedgerAsync(request, ct);
                result.Results.Add(detectionResult);

                if (detectionResult.Success)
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

            await _auditTrail.LogAsync("ShadowLedgerMapping.BatchProcessed", new
            {
                result.BatchId,
                result.TotalRequests,
                result.SuccessCount,
                result.FailureCount,
                result.Duration
            });

            return result;
        }

        private string DetectImpairmentType(ShadowLedgerDetectionRequest request)
        {
            if (!string.IsNullOrEmpty(request.ExplicitImpairmentType))
            {
                return request.ExplicitImpairmentType;
            }

            var accountType = request.ShadowAccountType?.ToUpperInvariant() ?? "";
            var accountName = request.ShadowAccountName?.ToUpperInvariant() ?? "";
            var rawData = request.RawData?.ToUpperInvariant() ?? "";

            if (accountType.Contains("SUSPENSE") || accountName.Contains("SUSPENSE"))
                return "SUSPENSE";

            if (accountType.Contains("AML") || accountName.Contains("AML") ||
                rawData.Contains("AML") || rawData.Contains("ANTI-MONEY"))
                return "AML_HOLD";

            if (accountType.Contains("NOSTRO") || accountName.Contains("NOSTRO"))
                return "NOSTRO_MIRROR";

            if (accountType.Contains("VOSTRO") || accountName.Contains("VOSTRO"))
                return "VOSTRO_MIRROR";

            if (accountType.Contains("CLEARING") || accountName.Contains("CLEARING") ||
                accountName.Contains("INTERNAL"))
                return "INTERNAL_CLEARING";

            if (rawData.Contains("BATCH") || rawData.Contains("PENDING BATCH"))
                return "PENDING_BATCH";

            if (rawData.Contains("QUEUE") || rawData.Contains("SERVER"))
                return "SERVER_QUEUE";

            if (rawData.Contains("COMPLIANCE") || rawData.Contains("REVIEW"))
                return "COMPLIANCE_REVIEW";

            if (rawData.Contains("FRAUD") || rawData.Contains("INVESTIGATION"))
                return "FRAUD_INVESTIGATION";

            if (rawData.Contains("SANCTION") || rawData.Contains("OFAC") || rawData.Contains("SDN"))
                return "SANCTIONS_SCREENING";

            if (rawData.Contains("SUPPRESSION") || rawData.Contains("HIDDEN BALANCE"))
                return "BALANCE_SUPPRESSION";

            if (rawData.Contains("HIDDEN WITHDRAWAL") || rawData.Contains("UNAUTHORIZED WITHDRAWAL"))
                return "HIDDEN_WITHDRAWAL";

            if (rawData.Contains("UNAUTHORIZED DRAW") || rawData.Contains("CREDIT LINE"))
                return "UNAUTHORIZED_DRAW";

            if (rawData.Contains("RECLASSIFICATION") || rawData.Contains("RECLASSIFIED"))
                return "LEDGER_RECLASSIFICATION";

            return "UNKNOWN";
        }

        private int GetEscalationLevel(string tier)
        {
            return tier switch
            {
                "OBSERVATION" => 0,
                "TECHNICAL_NUDGE" => 1,
                "OPERATIONS_ESCALATION" => 2,
                "COMPLIANCE_NOTICE" => 3,
                "EXECUTIVE_NOTICE" => 4,
                "REGULATORY_READINESS" => 5,
                _ => 0
            };
        }

        private int GetEscalationSlaHours(string tier)
        {
            return tier switch
            {
                "OBSERVATION" => 24,
                "TECHNICAL_NUDGE" => 48,
                "OPERATIONS_ESCALATION" => 72,
                "COMPLIANCE_NOTICE" => 120,
                "EXECUTIVE_NOTICE" => 168,
                "REGULATORY_READINESS" => 0,
                _ => 24
            };
        }
    }

    #region Request/Response Models

    public class ShadowLedgerPattern
    {
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public int SeverityLevel { get; set; }
    }

    public class ShadowLedgerDetectionRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string ShadowAccountNumber { get; set; } = string.Empty;
        public string ShadowAccountType { get; set; } = string.Empty;
        public string ShadowAccountName { get; set; } = string.Empty;
        public string OriginalAccountNumber { get; set; } = string.Empty;
        public string OriginalAccountType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal? BalanceBeforeImpairment { get; set; }
        public decimal? BalanceAfterImpairment { get; set; }
        public string ExplicitImpairmentType { get; set; } = string.Empty;
        public string DetectionMethod { get; set; } = string.Empty;
        public string DetectionSource { get; set; } = string.Empty;
        public string RawData { get; set; } = string.Empty;
        public string DetectedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class ShadowLedgerDetectionResult
    {
        public Guid MappingId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
        public ShadowLedgerMappingRecord MappingRecord { get; set; }
        public string ImpairmentType { get; set; } = string.Empty;
        public int ImpairmentSeverity { get; set; }
        public DateTime? LiabilityClockStart { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class ShadowLedgerMappingRecord
    {
        public Guid Id { get; set; }
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string ImpairmentType { get; set; } = string.Empty;
        public string ImpairmentDescription { get; set; } = string.Empty;
        public int ImpairmentSeverity { get; set; }
        public string ShadowAccountNumber { get; set; } = string.Empty;
        public string ShadowAccountType { get; set; } = string.Empty;
        public string ShadowAccountName { get; set; } = string.Empty;
        public string OriginalAccountNumber { get; set; } = string.Empty;
        public string OriginalAccountType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal BalanceBeforeImpairment { get; set; }
        public decimal BalanceAfterImpairment { get; set; }
        public decimal BalanceDifference { get; set; }
        public DateTime DetectedAt { get; set; }
        public DateTime? LiabilityClockStart { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public int SlaHours { get; set; }
        public bool SlaBreached { get; set; }
        public int? ImpairmentDurationMinutes { get; set; }
        public string MappingStatus { get; set; } = string.Empty;
        public string StatusReason { get; set; } = string.Empty;
        public DateTime? ResolvedAt { get; set; }
        public string EscalationTier { get; set; } = string.Empty;
        public int EscalationLevel { get; set; }
        public string EscalationReason { get; set; } = string.Empty;
        public DateTime? EscalatedAt { get; set; }
        public bool HumanGateRequired { get; set; }
        public string HumanGateActor { get; set; } = string.Empty;
        public bool HumanGateAcknowledged { get; set; }
        public DateTime? HumanGateAckAt { get; set; }
        public string DetectionMethod { get; set; } = string.Empty;
        public string DetectionSource { get; set; } = string.Empty;
        public string RawDataJson { get; set; } = string.Empty;
        public string MetadataJson { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? UpdatedAt { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class ShadowLedgerUpdateResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
        public string PreviousStatus { get; set; } = string.Empty;
        public string NewStatus { get; set; } = string.Empty;
        public int? ImpairmentDurationMinutes { get; set; }
    }

    public class ShadowLedgerAnalysisResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime AnalyzedAt { get; set; }
        public int TotalIncidents { get; set; }
        public int ResolvedIncidents { get; set; }
        public int ActiveIncidents { get; set; }
        public int SlaBreachedIncidents { get; set; }
        public Dictionary<string, int> IncidentsByType { get; set; } = new();
        public Dictionary<int, int> IncidentsBySeverity { get; set; } = new();
        public decimal TotalAmountImpaired { get; set; }
        public double AverageImpairmentDurationMinutes { get; set; }
        public string MostCommonImpairmentType { get; set; } = string.Empty;
        public bool RepeatPatternDetected { get; set; }
        public string PatternDescription { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
    }

    public class ShadowLedgerEscalationResult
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

    public class ShadowLedgerBatchResult
    {
        public Guid BatchId { get; set; }
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<ShadowLedgerDetectionResult> Results { get; set; } = new();
    }

    #endregion
}

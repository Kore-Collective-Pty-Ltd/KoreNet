using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities.SettlementAuthority;

namespace Fabric.Data.Services.SettlementAuthority
{
    public interface ISentinelWarRoomDashboardService
    {
        Task<WarRoomDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<SettlementHeatmap> GetSettlementHeatmapAsync(CancellationToken ct = default);
        Task<AckPostingGapReport> GetAckPostingGapsAsync(CancellationToken ct = default);
        Task<ActiveEscalationsView> GetActiveEscalationsAsync(CancellationToken ct = default);
        Task<EvidencePackRegistry> GetEvidencePackRegistryAsync(CancellationToken ct = default);
        Task<LedgerExposureMap> GetLedgerExposureMapAsync(CancellationToken ct = default);
        Task<WithdrawalChoreographyStatus> GetWithdrawalChoreographyStatusAsync(CancellationToken ct = default);
        Task<ControlActionResult> ExecuteControlActionAsync(ControlActionRequest request, CancellationToken ct = default);
    }

    public class SentinelWarRoomDashboardService : ISentinelWarRoomDashboardService
    {
        private readonly ILogger<SentinelWarRoomDashboardService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly FabricDbContext _dbContext;
        private readonly IForceReleaseNoticeEngineService _forceReleaseService;
        private readonly IRegulatorEvidencePackGeneratorService _evidencePackService;
        private readonly IRegulatorAutoSubmissionService _autoSubmissionService;

        public SentinelWarRoomDashboardService(
            ILogger<SentinelWarRoomDashboardService> logger,
            IAuditTrail auditTrail,
            FabricDbContext dbContext,
            IForceReleaseNoticeEngineService forceReleaseService,
            IRegulatorEvidencePackGeneratorService evidencePackService,
            IRegulatorAutoSubmissionService autoSubmissionService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _dbContext = dbContext;
            _forceReleaseService = forceReleaseService;
            _evidencePackService = evidencePackService;
            _autoSubmissionService = autoSubmissionService;
        }

        public async Task<WarRoomDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting war-room dashboard");

            try
            {
                var heatmap = await GetSettlementHeatmapAsync(ct);
                var ackGaps = await GetAckPostingGapsAsync(ct);
                var escalations = await GetActiveEscalationsAsync(ct);
                var evidencePacks = await GetEvidencePackRegistryAsync(ct);
                var exposureMap = await GetLedgerExposureMapAsync(ct);
                var withdrawalStatus = await GetWithdrawalChoreographyStatusAsync(ct);

                var events = await _dbContext.SettlementAuthorityEvents.ToListAsync(ct);
                var totalAmount = events.Sum(e => e.Amount);
                var settledAmount = events.Where(e => e.InternallyPosted).Sum(e => e.Amount);
                var pendingAmount = events.Where(e => !e.InternallyPosted).Sum(e => e.Amount);

                var notices = await _dbContext.SettlementAuthorityForceReleaseNotices.ToListAsync(ct);
                var cases = await _dbContext.SettlementAuthorityRegulatorCases.ToListAsync(ct);

                return new WarRoomDashboard
                {
                    GeneratedAt = DateTime.UtcNow,
                    SystemStatus = DetermineSystemStatus(escalations, ackGaps),
                    Summary = new DashboardSummary
                    {
                        TotalEvents = events.Count,
                        SettledEvents = events.Count(e => e.InternallyPosted),
                        PendingEvents = events.Count(e => !e.InternallyPosted),
                        SlaBreachedEvents = events.Count(e => e.SlaStatus == "BREACHED"),
                        TotalAmount = totalAmount,
                        SettledAmount = settledAmount,
                        PendingAmount = pendingAmount,
                        ActiveEscalations = escalations.TotalActive,
                        CriticalEscalations = escalations.CriticalCount,
                        PendingNotices = notices.Count(n => n.NoticeStatus == "GENERATED"),
                        PendingSubmissions = cases.Count(c => c.CaseStatus == "PENDING_APPROVAL")
                    },
                    SettlementHeatmap = heatmap,
                    AckPostingGaps = ackGaps,
                    ActiveEscalations = escalations,
                    EvidencePackRegistry = evidencePacks,
                    LedgerExposureMap = exposureMap,
                    WithdrawalChoreographyStatus = withdrawalStatus,
                    AvailableControls = GetAvailableControls()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get war-room dashboard");
                return new WarRoomDashboard { GeneratedAt = DateTime.UtcNow, SystemStatus = "ERROR", Error = ex.Message };
            }
        }

        public async Task<SettlementHeatmap> GetSettlementHeatmapAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting settlement heatmap");

            try
            {
                var events = await _dbContext.SettlementAuthorityEvents.ToListAsync(ct);

                var bankSlaMatrix = events
                    .GroupBy(e => e.SourceBank ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new BankSlaStatus
                    {
                        BankName = g.Key,
                        TotalEvents = g.Count(),
                        SettledEvents = g.Count(e => e.InternallyPosted),
                        PendingEvents = g.Count(e => !e.InternallyPosted),
                        SlaBreachedEvents = g.Count(e => e.SlaStatus == "BREACHED"),
                        TotalAmount = g.Sum(e => e.Amount),
                        SettledAmount = g.Where(e => e.InternallyPosted).Sum(e => e.Amount),
                        PendingAmount = g.Where(e => !e.InternallyPosted).Sum(e => e.Amount),
                        AverageSettlementTimeHours = CalculateAverageSettlementTime(g.ToList()),
                        SlaComplianceRate = g.Count() > 0 ? (decimal)g.Count(e => e.SlaStatus != "BREACHED") / g.Count() * 100 : 100,
                        HeatLevel = DetermineHeatLevel(g.ToList())
                    });

                var currencyBreakdown = events
                    .GroupBy(e => e.Currency ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new CurrencyStatus
                    {
                        Currency = g.Key,
                        TotalAmount = g.Sum(e => e.Amount),
                        SettledAmount = g.Where(e => e.InternallyPosted).Sum(e => e.Amount),
                        PendingAmount = g.Where(e => !e.InternallyPosted).Sum(e => e.Amount),
                        EventCount = g.Count()
                    });

                return new SettlementHeatmap
                {
                    GeneratedAt = DateTime.UtcNow,
                    BankSlaMatrix = bankSlaMatrix,
                    CurrencyBreakdown = currencyBreakdown,
                    OverallSlaComplianceRate = events.Count > 0 ? (decimal)events.Count(e => e.SlaStatus != "BREACHED") / events.Count * 100 : 100,
                    CriticalBanks = bankSlaMatrix.Where(kvp => kvp.Value.HeatLevel == "CRITICAL").Select(kvp => kvp.Key).ToList(),
                    WarningBanks = bankSlaMatrix.Where(kvp => kvp.Value.HeatLevel == "WARNING").Select(kvp => kvp.Key).ToList()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get settlement heatmap");
                return new SettlementHeatmap { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<AckPostingGapReport> GetAckPostingGapsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting ACK vs posting gaps");

            try
            {
                var events = await _dbContext.SettlementAuthorityEvents
                    .Where(e => e.BankAckReceived && !e.InternallyPosted)
                    .ToListAsync(ct);

                var gaps = events.Select(e => new AckPostingGap
                {
                    EventId = e.EventId,
                    KoreId = e.KoreId,
                    UETR = e.UETR,
                    BankName = e.SourceBank,
                    Amount = e.Amount,
                    Currency = e.Currency,
                    AckReceivedAt = e.BankAckReceivedAt,
                    GapDurationHours = e.BankAckReceivedAt.HasValue ? (decimal)(DateTime.UtcNow - e.BankAckReceivedAt.Value).TotalHours : 0,
                    SlaBreached = e.SlaStatus == "BREACHED",
                    Severity = DetermineGapSeverity(e)
                }).OrderByDescending(g => g.GapDurationHours).ToList();

                var bankBreakdown = gaps
                    .GroupBy(g => g.BankName ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new BankGapSummary
                    {
                        BankName = g.Key,
                        GapCount = g.Count(),
                        TotalAmount = g.Sum(x => x.Amount),
                        AverageGapHours = g.Average(x => x.GapDurationHours),
                        MaxGapHours = g.Max(x => x.GapDurationHours),
                        CriticalCount = g.Count(x => x.Severity == "CRITICAL"),
                        WarningCount = g.Count(x => x.Severity == "WARNING")
                    });

                return new AckPostingGapReport
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalGaps = gaps.Count,
                    TotalAmountInGap = gaps.Sum(g => g.Amount),
                    CriticalGaps = gaps.Count(g => g.Severity == "CRITICAL"),
                    WarningGaps = gaps.Count(g => g.Severity == "WARNING"),
                    Gaps = gaps,
                    BankBreakdown = bankBreakdown,
                    OldestGap = gaps.FirstOrDefault()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get ACK posting gaps");
                return new AckPostingGapReport { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<ActiveEscalationsView> GetActiveEscalationsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting active escalations");

            try
            {
                var escalations = await _dbContext.SettlementAuthoritySentinelEscalations
                    .Where(e => e.EscalationStatus != "RESOLVED")
                    .OrderByDescending(e => e.CurrentTier)
                    .ThenBy(e => e.TierSlaDeadline)
                    .ToListAsync(ct);

                var escalationItems = escalations.Select(e => new EscalationItem
                {
                    EscalationId = e.EscalationId,
                    EventId = e.EventId,
                    KoreId = e.KoreId,
                    UETR = e.UETR,
                    BankName = e.BankName,
                    Amount = e.Amount ?? 0,
                    Currency = e.Currency,
                    CurrentTier = e.CurrentTier,
                    TierName = e.TierName,
                    TriggerType = e.TriggerType,
                    EscalationStatus = e.EscalationStatus,
                    EscalationStartedAt = e.EscalationStartedAt,
                    CurrentTierStartedAt = e.TierStartedAt,
                    CurrentTierSlaDeadline = e.TierSlaDeadline,
                    TimeToSlaBreachMinutes = e.TierSlaDeadline.HasValue ? (int)(e.TierSlaDeadline.Value - DateTime.UtcNow).TotalMinutes : 0,
                    TierSlaBreached = e.TierSlaBreached,
                    HumanGateRequired = e.HumanGateRequired,
                    HumanGateAcknowledged = e.HumanGateAcknowledged,
                    Severity = DetermineEscalationSeverity(e)
                }).ToList();

                var tierBreakdown = escalationItems
                    .GroupBy(e => e.CurrentTier)
                    .ToDictionary(g => g.Key, g => new TierBreakdown
                    {
                        Tier = g.Key,
                        TierName = g.First().TierName ?? "UNKNOWN",
                        Count = g.Count(),
                        TotalAmount = g.Sum(e => e.Amount),
                        CriticalCount = g.Count(e => e.Severity == "CRITICAL")
                    });

                return new ActiveEscalationsView
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalActive = escalations.Count,
                    CriticalCount = escalationItems.Count(e => e.Severity == "CRITICAL"),
                    AwaitingHumanGate = escalations.Count(e => e.HumanGateRequired && !e.HumanGateAcknowledged),
                    TotalAmountAtRisk = escalations.Sum(e => e.Amount ?? 0),
                    Escalations = escalationItems,
                    TierBreakdown = tierBreakdown,
                    UpcomingSlaBreaches = escalationItems.Where(e => e.TimeToSlaBreachMinutes > 0 && e.TimeToSlaBreachMinutes <= 60).OrderBy(e => e.TimeToSlaBreachMinutes).ToList()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get active escalations");
                return new ActiveEscalationsView { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<EvidencePackRegistry> GetEvidencePackRegistryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting evidence pack registry");

            try
            {
                var packs = await _dbContext.SettlementAuthorityEvidencePacks.OrderByDescending(p => p.GeneratedAt).ToListAsync(ct);

                var packItems = packs.Select(p => new EvidencePackItem
                {
                    PackId = p.PackId,
                    EventId = p.EventId,
                    KoreId = p.KoreId,
                    UETR = p.UETR,
                    PackType = p.PackType,
                    TargetRegulator = p.TargetRegulator,
                    Jurisdiction = p.Jurisdiction,
                    BankName = p.BankName,
                    Amount = p.Amount ?? 0,
                    Currency = p.Currency,
                    PackStatus = p.PackStatus,
                    GeneratedAt = p.GeneratedAt,
                    IsSubmitted = p.IsSubmitted,
                    SubmittedAt = p.SubmittedAt,
                    AuditHash = p.PackHash
                }).ToList();

                var regulatorBreakdown = packItems
                    .GroupBy(p => p.TargetRegulator ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new RegulatorPackBreakdown
                    {
                        Regulator = g.Key,
                        TotalPacks = g.Count(),
                        SubmittedPacks = g.Count(p => p.IsSubmitted),
                        PendingPacks = g.Count(p => !p.IsSubmitted),
                        TotalAmount = g.Sum(p => p.Amount)
                    });

                return new EvidencePackRegistry
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalPacks = packs.Count,
                    SubmittedPacks = packs.Count(p => p.IsSubmitted),
                    PendingPacks = packs.Count(p => !p.IsSubmitted),
                    TotalAmountCovered = packs.Sum(p => p.Amount ?? 0),
                    Packs = packItems,
                    RegulatorBreakdown = regulatorBreakdown,
                    RecentPacks = packItems.Take(10).ToList()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get evidence pack registry");
                return new EvidencePackRegistry { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<LedgerExposureMap> GetLedgerExposureMapAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting ledger exposure map");

            try
            {
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures
                    .Where(e => e.IsExposureActive)
                    .OrderByDescending(e => e.NarrativeContradictionIndex)
                    .ToListAsync(ct);

                var exposureItems = exposures.Select(e => new LedgerExposureItem
                {
                    ExposureId = e.ExposureId,
                    EventId = e.EventId,
                    KoreId = e.KoreId,
                    UETR = e.UETR,
                    BankName = e.BankName,
                    TrapState = e.TrapState,
                    HoldClassification = e.HoldClassification,
                    InferredLedgerName = e.InferredLedgerName,
                    Amount = e.Amount ?? 0,
                    Currency = e.Currency,
                    NarrativeContradictionIndex = e.NarrativeContradictionIndex ?? 0,
                    SlaBreached = e.SlaBreachTimestamp.HasValue,
                    SlaBreachTimestamp = e.SlaBreachTimestamp,
                    ExposureDetectedAt = e.CreatedAt,
                    Severity = DetermineExposureSeverity(e)
                }).ToList();

                var bankBreakdown = exposureItems
                    .GroupBy(e => e.BankName ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new BankExposureBreakdown
                    {
                        BankName = g.Key,
                        ExposureCount = g.Count(),
                        TotalAmount = g.Sum(e => e.Amount),
                        AverageContradictionIndex = g.Average(e => e.NarrativeContradictionIndex),
                        CriticalCount = g.Count(e => e.Severity == "CRITICAL"),
                        TrapStateBreakdown = g.GroupBy(e => e.TrapState ?? "UNKNOWN").ToDictionary(tg => tg.Key, tg => tg.Count())
                    });

                var trapStateBreakdown = exposureItems
                    .GroupBy(e => e.TrapState ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new TrapStateBreakdown
                    {
                        TrapState = g.Key,
                        Count = g.Count(),
                        TotalAmount = g.Sum(e => e.Amount),
                        AverageContradictionIndex = g.Average(e => e.NarrativeContradictionIndex)
                    });

                return new LedgerExposureMap
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalExposures = exposures.Count,
                    TotalAmountExposed = exposures.Sum(e => e.Amount ?? 0),
                    CriticalExposures = exposureItems.Count(e => e.Severity == "CRITICAL"),
                    AverageContradictionIndex = exposureItems.Count > 0 ? exposureItems.Average(e => e.NarrativeContradictionIndex) : 0,
                    Exposures = exposureItems,
                    BankBreakdown = bankBreakdown,
                    TrapStateBreakdown = trapStateBreakdown,
                    HighestContradiction = exposureItems.FirstOrDefault()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get ledger exposure map");
                return new LedgerExposureMap { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<WithdrawalChoreographyStatus> GetWithdrawalChoreographyStatusAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Getting withdrawal choreography status");

            try
            {
                var plans = await _dbContext.SettlementAuthorityWithdrawalPlans.OrderByDescending(p => p.CreatedAt).ToListAsync(ct);
                var steps = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.ToListAsync(ct);

                var planItems = plans.Select(p => {
                    var planSteps = steps.Where(s => s.PlanId == p.PlanId).ToList();
                    return new WithdrawalPlanItem
                    {
                        PlanId = p.PlanId,
                        KoreId = p.KoreId,
                        PlanName = p.PlanName,
                        Strategy = p.Strategy,
                        PlanStatus = p.PlanStatus,
                        TotalAmount = p.TotalAmount,
                        Currency = p.Currency,
                        TotalBanks = p.TotalBanks,
                        TotalSteps = planSteps.Count,
                        CompletedSteps = planSteps.Count(s => s.StepStatus == "COMPLETED"),
                        BlockedSteps = planSteps.Count(s => s.IsBlocked),
                        PlannedAt = p.PlannedAt,
                        ExecutionStartedAt = p.ExecutionStartedAt,
                        ExecutionCompletedAt = p.ExecutionCompletedAt,
                        ProgressPercentage = planSteps.Count > 0 ? (decimal)planSteps.Count(s => s.StepStatus == "COMPLETED") / planSteps.Count * 100 : 0
                    };
                }).ToList();

                var strategyBreakdown = planItems
                    .GroupBy(p => p.Strategy ?? "UNKNOWN")
                    .ToDictionary(g => g.Key, g => new StrategyBreakdown
                    {
                        Strategy = g.Key,
                        PlanCount = g.Count(),
                        TotalAmount = g.Sum(p => p.TotalAmount),
                        CompletedCount = g.Count(p => p.PlanStatus == "COMPLETED"),
                        InProgressCount = g.Count(p => p.PlanStatus == "IN_PROGRESS"),
                        BlockedCount = g.Count(p => p.PlanStatus == "BLOCKED")
                    });

                return new WithdrawalChoreographyStatus
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalPlans = plans.Count,
                    ActivePlans = plans.Count(p => p.PlanStatus == "IN_PROGRESS"),
                    CompletedPlans = plans.Count(p => p.PlanStatus == "COMPLETED"),
                    BlockedPlans = plans.Count(p => p.PlanStatus == "BLOCKED"),
                    TotalAmountPlanned = plans.Sum(p => p.TotalAmount),
                    TotalAmountWithdrawn = plans.Where(p => p.PlanStatus == "COMPLETED").Sum(p => p.TotalAmount),
                    Plans = planItems,
                    StrategyBreakdown = strategyBreakdown,
                    RecentPlans = planItems.Take(10).ToList()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to get withdrawal choreography status");
                return new WithdrawalChoreographyStatus { GeneratedAt = DateTime.UtcNow, Error = ex.Message };
            }
        }

        public async Task<ControlActionResult> ExecuteControlActionAsync(ControlActionRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("SWRD_V77777.7.7: Executing control action - Action={Action}, EventId={EventId}", request.Action, request.EventId);

            try
            {
                switch (request.Action?.ToUpperInvariant())
                {
                    case "GENERATE_NOTICE":
                        var noticeResult = await _forceReleaseService.GenerateNoticeAsync(
                            new ForceReleaseInput { EventId = request.EventId ?? string.Empty, BankName = request.BankCode ?? string.Empty }, ct);
                        return new ControlActionResult { Success = noticeResult.Success, Action = request.Action, Message = noticeResult.Success ? "Notice generated" : noticeResult.Error };

                    case "GENERATE_PACK":
                        var packResult = await _evidencePackService.GeneratePackAsync(
                            new EvidencePackInput { EventId = request.EventId ?? string.Empty, Regulator = request.TargetRegulator ?? "SARB" }, ct);
                        return new ControlActionResult { Success = packResult.Success, Action = request.Action, Message = packResult.Success ? "Evidence pack generated" : packResult.Error };

                    case "ARM_AUTO_SUBMIT":
                        await _autoSubmissionService.ProcessAutoSubmissionsAsync(ct);
                        return new ControlActionResult { Success = true, Action = request.Action, Message = "Auto-submission processing triggered" };

                    default:
                        return new ControlActionResult { Success = false, Action = request.Action, Message = $"Unknown action: {request.Action}" };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWRD_V77777.7.7: Failed to execute control action");
                return new ControlActionResult { Success = false, Action = request.Action, Message = ex.Message };
            }
        }

        private string DetermineSystemStatus(ActiveEscalationsView escalations, AckPostingGapReport ackGaps)
        {
            if (escalations.CriticalCount > 0 || ackGaps.CriticalGaps > 5) return "CRITICAL";
            if (escalations.TotalActive > 10 || ackGaps.TotalGaps > 20) return "WARNING";
            return "NORMAL";
        }

        private decimal CalculateAverageSettlementTime(List<SettlementAuthorityEventEntity> events)
        {
            var settledEvents = events.Where(e => e.InternallyPosted && e.InternallyPostedAt.HasValue && e.BankAckReceivedAt.HasValue).ToList();
            if (!settledEvents.Any()) return 0;
            return (decimal)settledEvents.Average(e => (e.InternallyPostedAt!.Value - e.BankAckReceivedAt!.Value).TotalHours);
        }

        private string DetermineHeatLevel(List<SettlementAuthorityEventEntity> events)
        {
            var breachRate = events.Count > 0 ? (decimal)events.Count(e => e.SlaStatus == "BREACHED") / events.Count : 0;
            if (breachRate > 0.3m) return "CRITICAL";
            if (breachRate > 0.1m) return "WARNING";
            return "NORMAL";
        }

        private string DetermineGapSeverity(SettlementAuthorityEventEntity e)
        {
            var gapHours = e.BankAckReceivedAt.HasValue ? (DateTime.UtcNow - e.BankAckReceivedAt.Value).TotalHours : 0;
            if (gapHours > 24 || e.SlaStatus == "BREACHED") return "CRITICAL";
            if (gapHours > 4) return "WARNING";
            return "NORMAL";
        }

        private string DetermineEscalationSeverity(SettlementAuthoritySentinelEscalationEntity e)
        {
            if (e.CurrentTier >= 4 || e.TierSlaBreached) return "CRITICAL";
            if (e.CurrentTier >= 2) return "WARNING";
            return "NORMAL";
        }

        private string DetermineExposureSeverity(SettlementAuthorityLedgerExposureEntity e)
        {
            if ((e.NarrativeContradictionIndex ?? 0) > 0.7m || e.SlaBreachTimestamp.HasValue) return "CRITICAL";
            if ((e.NarrativeContradictionIndex ?? 0) > 0.3m) return "WARNING";
            return "NORMAL";
        }

        private List<ControlAction> GetAvailableControls() => new()
        {
            new ControlAction { Action = "GENERATE_NOTICE", Description = "Generate force release notice", RequiresEventId = true },
            new ControlAction { Action = "GENERATE_PACK", Description = "Generate evidence pack", RequiresEventId = true },
            new ControlAction { Action = "ARM_AUTO_SUBMIT", Description = "Arm auto-submission", RequiresEventId = true }
        };
    }

    public class WarRoomDashboard { public DateTime GeneratedAt { get; set; } public string? SystemStatus { get; set; } public DashboardSummary? Summary { get; set; } public SettlementHeatmap? SettlementHeatmap { get; set; } public AckPostingGapReport? AckPostingGaps { get; set; } public ActiveEscalationsView? ActiveEscalations { get; set; } public EvidencePackRegistry? EvidencePackRegistry { get; set; } public LedgerExposureMap? LedgerExposureMap { get; set; } public WithdrawalChoreographyStatus? WithdrawalChoreographyStatus { get; set; } public List<ControlAction>? AvailableControls { get; set; } public string? Error { get; set; } }
    public class DashboardSummary { public int TotalEvents { get; set; } public int SettledEvents { get; set; } public int PendingEvents { get; set; } public int SlaBreachedEvents { get; set; } public decimal TotalAmount { get; set; } public decimal SettledAmount { get; set; } public decimal PendingAmount { get; set; } public int ActiveEscalations { get; set; } public int CriticalEscalations { get; set; } public int PendingNotices { get; set; } public int PendingSubmissions { get; set; } }
    public class SettlementHeatmap { public DateTime GeneratedAt { get; set; } public Dictionary<string, BankSlaStatus> BankSlaMatrix { get; set; } = new(); public Dictionary<string, CurrencyStatus> CurrencyBreakdown { get; set; } = new(); public decimal OverallSlaComplianceRate { get; set; } public List<string> CriticalBanks { get; set; } = new(); public List<string> WarningBanks { get; set; } = new(); public string? Error { get; set; } }
    public class BankSlaStatus { public string BankName { get; set; } = string.Empty; public int TotalEvents { get; set; } public int SettledEvents { get; set; } public int PendingEvents { get; set; } public int SlaBreachedEvents { get; set; } public decimal TotalAmount { get; set; } public decimal SettledAmount { get; set; } public decimal PendingAmount { get; set; } public decimal AverageSettlementTimeHours { get; set; } public decimal SlaComplianceRate { get; set; } public string? HeatLevel { get; set; } }
    public class CurrencyStatus { public string Currency { get; set; } = string.Empty; public decimal TotalAmount { get; set; } public decimal SettledAmount { get; set; } public decimal PendingAmount { get; set; } public int EventCount { get; set; } }
    public class AckPostingGapReport { public DateTime GeneratedAt { get; set; } public int TotalGaps { get; set; } public decimal TotalAmountInGap { get; set; } public int CriticalGaps { get; set; } public int WarningGaps { get; set; } public List<AckPostingGap> Gaps { get; set; } = new(); public Dictionary<string, BankGapSummary> BankBreakdown { get; set; } = new(); public AckPostingGap? OldestGap { get; set; } public string? Error { get; set; } }
    public class AckPostingGap { public string EventId { get; set; } = string.Empty; public string KoreId { get; set; } = string.Empty; public string? UETR { get; set; } public string? BankName { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public DateTime? AckReceivedAt { get; set; } public decimal GapDurationHours { get; set; } public bool SlaBreached { get; set; } public string? Severity { get; set; } }
    public class BankGapSummary { public string BankName { get; set; } = string.Empty; public int GapCount { get; set; } public decimal TotalAmount { get; set; } public decimal AverageGapHours { get; set; } public decimal MaxGapHours { get; set; } public int CriticalCount { get; set; } public int WarningCount { get; set; } }
    public class ActiveEscalationsView { public DateTime GeneratedAt { get; set; } public int TotalActive { get; set; } public int CriticalCount { get; set; } public int AwaitingHumanGate { get; set; } public decimal TotalAmountAtRisk { get; set; } public List<EscalationItem> Escalations { get; set; } = new(); public Dictionary<int, TierBreakdown> TierBreakdown { get; set; } = new(); public List<EscalationItem> UpcomingSlaBreaches { get; set; } = new(); public string? Error { get; set; } }
    public class EscalationItem { public string EscalationId { get; set; } = string.Empty; public string EventId { get; set; } = string.Empty; public string KoreId { get; set; } = string.Empty; public string? UETR { get; set; } public string? BankName { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public int CurrentTier { get; set; } public string? TierName { get; set; } public string? TriggerType { get; set; } public string? EscalationStatus { get; set; } public DateTime EscalationStartedAt { get; set; } public DateTime? CurrentTierStartedAt { get; set; } public DateTime? CurrentTierSlaDeadline { get; set; } public int TimeToSlaBreachMinutes { get; set; } public bool TierSlaBreached { get; set; } public bool HumanGateRequired { get; set; } public bool HumanGateAcknowledged { get; set; } public string? Severity { get; set; } }
    public class TierBreakdown { public int Tier { get; set; } public string TierName { get; set; } = string.Empty; public int Count { get; set; } public decimal TotalAmount { get; set; } public int CriticalCount { get; set; } }
    public class EvidencePackRegistry { public DateTime GeneratedAt { get; set; } public int TotalPacks { get; set; } public int SubmittedPacks { get; set; } public int PendingPacks { get; set; } public decimal TotalAmountCovered { get; set; } public List<EvidencePackItem> Packs { get; set; } = new(); public Dictionary<string, RegulatorPackBreakdown> RegulatorBreakdown { get; set; } = new(); public List<EvidencePackItem> RecentPacks { get; set; } = new(); public string? Error { get; set; } }
    public class EvidencePackItem { public string PackId { get; set; } = string.Empty; public string EventId { get; set; } = string.Empty; public string KoreId { get; set; } = string.Empty; public string? UETR { get; set; } public string? PackType { get; set; } public string? TargetRegulator { get; set; } public string? Jurisdiction { get; set; } public string? BankName { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? PackStatus { get; set; } public DateTime GeneratedAt { get; set; } public bool IsSubmitted { get; set; } public DateTime? SubmittedAt { get; set; } public string? AuditHash { get; set; } }
    public class RegulatorPackBreakdown { public string Regulator { get; set; } = string.Empty; public int TotalPacks { get; set; } public int SubmittedPacks { get; set; } public int PendingPacks { get; set; } public decimal TotalAmount { get; set; } }
    public class LedgerExposureMap { public DateTime GeneratedAt { get; set; } public int TotalExposures { get; set; } public decimal TotalAmountExposed { get; set; } public int CriticalExposures { get; set; } public decimal AverageContradictionIndex { get; set; } public List<LedgerExposureItem> Exposures { get; set; } = new(); public Dictionary<string, BankExposureBreakdown> BankBreakdown { get; set; } = new(); public Dictionary<string, TrapStateBreakdown> TrapStateBreakdown { get; set; } = new(); public LedgerExposureItem? HighestContradiction { get; set; } public string? Error { get; set; } }
    public class LedgerExposureItem { public string ExposureId { get; set; } = string.Empty; public string EventId { get; set; } = string.Empty; public string KoreId { get; set; } = string.Empty; public string? UETR { get; set; } public string? BankName { get; set; } public string? TrapState { get; set; } public string? HoldClassification { get; set; } public string? InferredLedgerName { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public decimal NarrativeContradictionIndex { get; set; } public bool SlaBreached { get; set; } public DateTime? SlaBreachTimestamp { get; set; } public DateTime ExposureDetectedAt { get; set; } public string? Severity { get; set; } }
    public class BankExposureBreakdown { public string BankName { get; set; } = string.Empty; public int ExposureCount { get; set; } public decimal TotalAmount { get; set; } public decimal AverageContradictionIndex { get; set; } public int CriticalCount { get; set; } public Dictionary<string, int> TrapStateBreakdown { get; set; } = new(); }
    public class TrapStateBreakdown { public string TrapState { get; set; } = string.Empty; public int Count { get; set; } public decimal TotalAmount { get; set; } public decimal AverageContradictionIndex { get; set; } }
    public class WithdrawalChoreographyStatus { public DateTime GeneratedAt { get; set; } public int TotalPlans { get; set; } public int ActivePlans { get; set; } public int CompletedPlans { get; set; } public int BlockedPlans { get; set; } public decimal TotalAmountPlanned { get; set; } public decimal TotalAmountWithdrawn { get; set; } public List<WithdrawalPlanItem> Plans { get; set; } = new(); public Dictionary<string, StrategyBreakdown> StrategyBreakdown { get; set; } = new(); public List<WithdrawalPlanItem> RecentPlans { get; set; } = new(); public string? Error { get; set; } }
    public class WithdrawalPlanItem { public string PlanId { get; set; } = string.Empty; public string KoreId { get; set; } = string.Empty; public string? PlanName { get; set; } public string? Strategy { get; set; } public string? PlanStatus { get; set; } public decimal TotalAmount { get; set; } public string? Currency { get; set; } public int TotalBanks { get; set; } public int TotalSteps { get; set; } public int CompletedSteps { get; set; } public int BlockedSteps { get; set; } public DateTime? PlannedAt { get; set; } public DateTime? ExecutionStartedAt { get; set; } public DateTime? ExecutionCompletedAt { get; set; } public decimal ProgressPercentage { get; set; } }
    public class StrategyBreakdown { public string Strategy { get; set; } = string.Empty; public int PlanCount { get; set; } public decimal TotalAmount { get; set; } public int CompletedCount { get; set; } public int InProgressCount { get; set; } public int BlockedCount { get; set; } }
    public class ControlAction { public string Action { get; set; } = string.Empty; public string? Description { get; set; } public bool RequiresEventId { get; set; } }
    public class ControlActionRequest { public string? Action { get; set; } public string? EventId { get; set; } public string? BankCode { get; set; } public string? TargetRegulator { get; set; } public string? Jurisdiction { get; set; } }
    public class ControlActionResult { public bool Success { get; set; } public string? Action { get; set; } public string? Message { get; set; } }
}

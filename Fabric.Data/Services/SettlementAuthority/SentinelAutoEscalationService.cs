using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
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
    public interface ISentinelAutoEscalationService
    {
        Task<EscalationResult> CreateEscalationAsync(EscalationInput input, CancellationToken ct = default);
        Task<EscalationResult> TriggerEscalationAsync(string eventId, string trigger, CancellationToken ct = default);
        Task<EscalationResult> AdvanceTierAsync(string escalationId, CancellationToken ct = default);
        Task<List<SettlementAuthoritySentinelEscalationEntity>> GetActiveEscalationsAsync(CancellationToken ct = default);
        Task<List<SettlementAuthoritySentinelEscalationEntity>> GetActiveEscalationsAsync(string? bankName, CancellationToken ct = default);
        Task<List<SettlementAuthoritySentinelEscalationEntity>> GetEscalationsByEventAsync(string eventId, CancellationToken ct = default);
        Task ProcessSlaBreachesAsync(CancellationToken ct = default);
        Task<int> ProcessPendingEscalationsAsync(CancellationToken ct = default);
        Task<SentinelSummary> GetSentinelSummaryAsync(CancellationToken ct = default);
        Task<EscalationSummary> GetEscalationSummaryAsync(CancellationToken ct = default);
        Task<EscalationResult> TriggerEscalationAsync(EscalationTriggerInput input, CancellationToken ct = default);
        Task<EscalationResult> ProcessEventForEscalationAsync(string eventId, CancellationToken ct = default);
        Task<EscalationResult> ProcessEventForEscalationAsync(Guid eventId, CancellationToken ct = default);
        Task<EscalationResult> AdvanceEscalationTierAsync(string escalationId, CancellationToken ct = default);
        Task<EscalationResult> AdvanceEscalationTierAsync(Guid escalationId, CancellationToken ct = default);
        Task<EscalationResult> AcknowledgeHumanGateAsync(string escalationId, string acknowledger, CancellationToken ct = default);
        Task<EscalationResult> AcknowledgeHumanGateAsync(Guid escalationId, string actor, string? reason, CancellationToken ct = default);
        Task<EscalationResult> AcknowledgeHumanGateAsync(string escalationId, string acknowledger, string? reason, CancellationToken ct = default);
    }

    public class SentinelAutoEscalationService : ISentinelAutoEscalationService
    {
        private readonly ILogger<SentinelAutoEscalationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        private static readonly Dictionary<int, (string Name, int SlaMinutes, bool RequiresHumanGate)> TierConfig = new()
        {
            [0] = ("OBSERVATION", 1440, false),
            [1] = ("TECHNICAL_NUDGE", 2880, false),
            [2] = ("OPERATIONS_ESCALATION", 4320, false),
            [3] = ("COMPLIANCE_NOTICE", 7200, false),
            [4] = ("EXECUTIVE_NOTICE", 10080, false),
            [5] = ("REGULATORY_READINESS", 0, true)
        };

        public SentinelAutoEscalationService(ILogger<SentinelAutoEscalationService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<EscalationResult> CreateEscalationAsync(EscalationInput input, CancellationToken ct = default)
        {
            var operationId = $"SENTINEL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("SENTINEL_V7.7.7: Creating escalation - EventId={EventId}, Trigger={Trigger}", input.EventId, input.Trigger);

            try
            {
                var tierInfo = TierConfig[0];
                var escalation = new SettlementAuthoritySentinelEscalationEntity
                {
                    EscalationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    EventId = input.EventId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    KoreId = input.KoreId ?? _koreIdService.GenerateSettlementKoreId(),
                    UETR = input.UETR,
                    BankName = input.BankName ?? "UNKNOWN",
                    BankSwift = input.BankSwift,
                    TriggerType = input.Trigger ?? "MANUAL",
                    TriggerReason = input.TriggerDescription ?? "Manual escalation triggered",
                    CurrentTier = 0,
                    TierName = tierInfo.Name,
                    TierSlaMinutes = tierInfo.SlaMinutes,
                    TierStartedAt = DateTime.UtcNow,
                    TierSlaDeadline = DateTime.UtcNow.AddMinutes(tierInfo.SlaMinutes),
                    EscalationStatus = "ACTIVE",
                    HumanGateRequired = tierInfo.RequiresHumanGate,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "SENTINEL_V7.7.7"
                };
                escalation.EscalationHash = ComputeHash($"{escalation.EscalationId}|{escalation.EventId}|{escalation.CurrentTier}|{DateTime.UtcNow:O}");

                _dbContext.SettlementAuthoritySentinelEscalations.Add(escalation);
                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("SENTINEL_EscalationCreated", new { operationId, escalationId = escalation.EscalationId, tier = 0, timestamp = DateTime.UtcNow });

                return new EscalationResult { OperationId = operationId, EscalationId = escalation.EscalationId, Success = true, CurrentTier = 0, TierName = tierInfo.Name, SlaDeadline = escalation.TierSlaDeadline };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SENTINEL_V7.7.7: Failed to create escalation");
                return new EscalationResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<EscalationResult> TriggerEscalationAsync(string eventId, string trigger, CancellationToken ct = default)
        {
            var operationId = $"SENTINEL-TRIGGER-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var existing = await _dbContext.SettlementAuthoritySentinelEscalations.FirstOrDefaultAsync(e => e.EventId == eventId && e.EscalationStatus == "ACTIVE", ct);
                if (existing != null) return new EscalationResult { OperationId = operationId, EscalationId = existing.EscalationId, Success = true, CurrentTier = existing.CurrentTier, Message = "Escalation already exists" };

                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                return await CreateEscalationAsync(new EscalationInput
                {
                    EventId = eventId,
                    KoreId = settlementEvent?.KoreId,
                    UETR = settlementEvent?.UETR,
                    BankName = settlementEvent?.SourceBank,
                    Trigger = trigger,
                    TriggerDescription = $"Auto-triggered: {trigger}",
                    Amount = settlementEvent?.Amount,
                    Currency = settlementEvent?.Currency
                }, ct);
            }
            catch (Exception ex) { return new EscalationResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<EscalationResult> AdvanceTierAsync(string escalationId, CancellationToken ct = default)
        {
            var operationId = $"SENTINEL-ADVANCE-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var escalation = await _dbContext.SettlementAuthoritySentinelEscalations.FirstOrDefaultAsync(e => e.EscalationId == escalationId, ct);
                if (escalation == null) return new EscalationResult { OperationId = operationId, Success = false, Error = $"Escalation not found: {escalationId}" };

                if (escalation.CurrentTier >= 5) return new EscalationResult { OperationId = operationId, EscalationId = escalationId, Success = true, CurrentTier = escalation.CurrentTier, Message = "Already at maximum tier" };

                var nextTier = escalation.CurrentTier + 1;
                var tierInfo = TierConfig[nextTier];

                if (tierInfo.RequiresHumanGate && !escalation.HumanGateAcknowledged)
                {
                    escalation.HumanGateRequired = true;
                    escalation.UpdatedAt = DateTime.UtcNow;
                    await _dbContext.SaveChangesAsync(ct);
                    return new EscalationResult { OperationId = operationId, EscalationId = escalationId, Success = true, CurrentTier = escalation.CurrentTier, Message = "Human gate approval required for next tier", RequiresHumanGate = true };
                }

                escalation.CurrentTier = nextTier;
                escalation.TierName = tierInfo.Name;
                escalation.TierSlaMinutes = tierInfo.SlaMinutes;
                escalation.TierStartedAt = DateTime.UtcNow;
                escalation.TierSlaDeadline = tierInfo.SlaMinutes > 0 ? DateTime.UtcNow.AddMinutes(tierInfo.SlaMinutes) : null;
                escalation.HumanGateRequired = tierInfo.RequiresHumanGate;
                escalation.UpdatedAt = DateTime.UtcNow;
                escalation.EscalationHash = ComputeHash($"{escalation.EscalationId}|{escalation.EventId}|{escalation.CurrentTier}|{DateTime.UtcNow:O}");

                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("SENTINEL_TierAdvanced", new { operationId, escalationId, fromTier = nextTier - 1, toTier = nextTier, timestamp = DateTime.UtcNow });

                return new EscalationResult { OperationId = operationId, EscalationId = escalationId, Success = true, CurrentTier = nextTier, TierName = tierInfo.Name, SlaDeadline = escalation.TierSlaDeadline };
            }
            catch (Exception ex) { return new EscalationResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthoritySentinelEscalationEntity>> GetActiveEscalationsAsync(CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthoritySentinelEscalations.Where(e => e.EscalationStatus == "ACTIVE").OrderByDescending(e => e.CurrentTier).ThenBy(e => e.TierSlaDeadline).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthoritySentinelEscalationEntity>> GetActiveEscalationsAsync(string? bankName, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthoritySentinelEscalations.Where(e => e.EscalationStatus == "ACTIVE");
            if (!string.IsNullOrEmpty(bankName))
                query = query.Where(e => e.BankName == bankName);
            return await query.OrderByDescending(e => e.CurrentTier).ThenBy(e => e.TierSlaDeadline).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthoritySentinelEscalationEntity>> GetEscalationsByEventAsync(string eventId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthoritySentinelEscalations.Where(e => e.EventId == eventId).OrderByDescending(e => e.CreatedAt).ToListAsync(ct);
        }

        public async Task ProcessSlaBreachesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SENTINEL_V7.7.7: Processing SLA breaches");
            try
            {
                var now = DateTime.UtcNow;
                var breachedEscalations = await _dbContext.SettlementAuthoritySentinelEscalations.Where(e => e.EscalationStatus == "ACTIVE" && e.TierSlaDeadline != null && e.TierSlaDeadline < now && !e.HumanGateRequired).ToListAsync(ct);

                foreach (var escalation in breachedEscalations)
                {
                    await AdvanceTierAsync(escalation.EscalationId, ct);
                }

                var ackWithNoPost = await _dbContext.SettlementAuthorityEvents.Where(e => e.BankAckReceived && !e.InternallyPosted && e.BankAckReceivedAt != null && e.BankAckReceivedAt < now.AddHours(-24)).ToListAsync(ct);

                foreach (var evt in ackWithNoPost)
                {
                    var existing = await _dbContext.SettlementAuthoritySentinelEscalations.AnyAsync(e => e.EventId == evt.EventId && e.EscalationStatus == "ACTIVE", ct);
                    if (!existing) await TriggerEscalationAsync(evt.EventId, "T0_ACK_NO_POST", ct);
                }

                await _auditTrail.LogAsync("SENTINEL_SlaBreachProcessing", new { breachedCount = breachedEscalations.Count, newEscalations = ackWithNoPost.Count, timestamp = now });
            }
            catch (Exception ex) { _logger.LogError(ex, "SENTINEL_V7.7.7: Failed to process SLA breaches"); }
        }

        public async Task<SentinelSummary> GetSentinelSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var escalations = await _dbContext.SettlementAuthoritySentinelEscalations.ToListAsync(ct);
                var now = DateTime.UtcNow;
                return new SentinelSummary
                {
                    GeneratedAt = now,
                    TotalEscalations = escalations.Count,
                    ActiveEscalations = escalations.Count(e => e.EscalationStatus == "ACTIVE"),
                    ResolvedEscalations = escalations.Count(e => e.EscalationStatus == "RESOLVED"),
                    PendingHumanGate = escalations.Count(e => e.HumanGateRequired && !e.HumanGateAcknowledged),
                    TierBreakdown = escalations.Where(e => e.EscalationStatus == "ACTIVE").GroupBy(e => e.CurrentTier).ToDictionary(g => g.Key, g => g.Count()),
                    BankBreakdown = escalations.GroupBy(e => e.BankName).ToDictionary(g => g.Key, g => g.Count()),
                    BreachingSlaCount = escalations.Count(e => e.EscalationStatus == "ACTIVE" && e.TierSlaDeadline != null && e.TierSlaDeadline < now),
                    TotalAmount = escalations.Sum(e => e.Amount ?? 0)
                };
            }
            catch (Exception ex) { return new SentinelSummary { Error = ex.Message }; }
        }

        public async Task<int> ProcessPendingEscalationsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SENTINEL_V7.7.7: Processing pending escalations");
            try
            {
                await ProcessSlaBreachesAsync(ct);
                var processed = await _dbContext.SettlementAuthoritySentinelEscalations.CountAsync(e => e.EscalationStatus == "ACTIVE", ct);
                return processed;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SENTINEL_V7.7.7: Failed to process pending escalations");
                return 0;
            }
        }

        public async Task<EscalationSummary> GetEscalationSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var escalations = await _dbContext.SettlementAuthoritySentinelEscalations.ToListAsync(ct);
                var now = DateTime.UtcNow;
                return new EscalationSummary
                {
                    GeneratedAt = now,
                    TotalEscalations = escalations.Count,
                    ActiveEscalations = escalations.Count(e => e.EscalationStatus == "ACTIVE"),
                    PendingHumanGate = escalations.Count(e => e.HumanGateRequired && !e.HumanGateAcknowledged),
                    ResolvedEscalations = escalations.Count(e => e.EscalationStatus == "RESOLVED"),
                    Tier1Count = escalations.Count(e => e.CurrentTier == 1),
                    Tier2Count = escalations.Count(e => e.CurrentTier == 2),
                    Tier3Count = escalations.Count(e => e.CurrentTier >= 3),
                    TotalEscalatedAmount = escalations.Sum(e => e.Amount ?? 0),
                    Currency = "ZAR",
                    EscalationsByBank = escalations.GroupBy(e => e.BankName).Select(g => new EscalationSummaryItem { Category = g.Key, Count = g.Count(), TotalAmount = g.Sum(e => e.Amount ?? 0) }).ToList(),
                    EscalationsByType = escalations.GroupBy(e => e.TriggerType).Select(g => new EscalationSummaryItem { Category = g.Key, Count = g.Count(), TotalAmount = g.Sum(e => e.Amount ?? 0) }).ToList()
                };
            }
            catch (Exception ex) { return new EscalationSummary { Error = ex.Message }; }
        }

        public async Task<EscalationResult> TriggerEscalationAsync(EscalationTriggerInput input, CancellationToken ct = default)
        {
            return await TriggerEscalationAsync(input.EventId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), input.TriggerType ?? input.EscalationType ?? "MANUAL", ct);
        }

        public async Task<EscalationResult> ProcessEventForEscalationAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"SENTINEL-PROCESS-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new EscalationResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                if (settlementEvent.BankAckReceived && !settlementEvent.InternallyPosted)
                {
                    return await TriggerEscalationAsync(eventId, "T0_ACK_NO_POST", ct);
                }

                return new EscalationResult { OperationId = operationId, Success = true, Message = "No escalation required for this event" };
            }
            catch (Exception ex) { return new EscalationResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<EscalationResult> AdvanceEscalationTierAsync(string escalationId, CancellationToken ct = default)
        {
            return await AdvanceTierAsync(escalationId, ct);
        }

        public async Task<EscalationResult> AcknowledgeHumanGateAsync(string escalationId, string acknowledger, CancellationToken ct = default)
        {
            return await AcknowledgeHumanGateAsync(escalationId, acknowledger, null, ct);
        }

        public async Task<EscalationResult> AcknowledgeHumanGateAsync(string escalationId, string acknowledger, string? reason, CancellationToken ct = default)
        {
            var operationId = $"SENTINEL-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var escalation = await _dbContext.SettlementAuthoritySentinelEscalations.FirstOrDefaultAsync(e => e.EscalationId == escalationId, ct);
                if (escalation == null) return new EscalationResult { OperationId = operationId, Success = false, Error = $"Escalation not found: {escalationId}" };

                escalation.HumanGateAcknowledged = true;
                escalation.HumanGateAcknowledgedAt = DateTime.UtcNow;
                escalation.HumanGateAcknowledgedBy = acknowledger;
                escalation.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("SENTINEL_HumanGateAcknowledged", new { operationId, escalationId, acknowledger, reason, timestamp = DateTime.UtcNow });

                return new EscalationResult { OperationId = operationId, EscalationId = escalationId, Success = true, CurrentTier = escalation.CurrentTier, Message = $"Human gate acknowledged by {acknowledger}" };
            }
            catch (Exception ex) { return new EscalationResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<EscalationResult> ProcessEventForEscalationAsync(Guid eventId, CancellationToken ct = default)
        {
            return await ProcessEventForEscalationAsync(eventId.ToString(), ct);
        }

        public async Task<EscalationResult> AdvanceEscalationTierAsync(Guid escalationId, CancellationToken ct = default)
        {
            return await AdvanceEscalationTierAsync(escalationId.ToString(), ct);
        }

        public async Task<EscalationResult> AcknowledgeHumanGateAsync(Guid escalationId, string actor, string? reason, CancellationToken ct = default)
        {
            return await AcknowledgeHumanGateAsync(escalationId.ToString(), actor, reason, ct);
        }

        private string ComputeHash(string content){ using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class EscalationInput { public string? EventId { get; set; } public string? KoreId { get; set; } public string? UETR { get; set; } public string? BankName { get; set; } public string? BankSwift { get; set; } public string? Trigger { get; set; } public string? TriggerDescription { get; set; } public decimal? Amount { get; set; } public string? Currency { get; set; } }
    public class EscalationResult { public string? OperationId { get; set; } public string? EscalationId { get; set; } public bool Success { get; set; } public int CurrentTier { get; set; } public string? TierName { get; set; } public DateTime? SlaDeadline { get; set; } public string? Message { get; set; } public bool RequiresHumanGate { get; set; } public string? Error { get; set; } }
    public class SentinelSummary { public DateTime GeneratedAt { get; set; } public int TotalEscalations { get; set; } public int ActiveEscalations { get; set; } public int ResolvedEscalations { get; set; } public int PendingHumanGate { get; set; } public Dictionary<int, int> TierBreakdown { get; set; } = new(); public Dictionary<string, int> BankBreakdown { get; set; } = new(); public int BreachingSlaCount { get; set; } public decimal TotalAmount { get; set; } public string? Error { get; set; } }
}

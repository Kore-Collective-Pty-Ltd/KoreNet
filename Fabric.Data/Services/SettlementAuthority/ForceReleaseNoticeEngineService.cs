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
    public interface IForceReleaseNoticeEngineService
    {
        Task<ForceReleaseResult> GenerateNoticeAsync(ForceReleaseInput input, CancellationToken ct = default);
        Task<ForceReleaseResult> GenerateNoticeForEventAsync(string eventId, string bankName, CancellationToken ct = default);
        Task<ForceReleaseResult> MarkNoticeDeliveredAsync(string noticeId, CancellationToken ct = default);
        Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesByEventAsync(string eventId, CancellationToken ct = default);
        Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesByBankAsync(string bankName, CancellationToken ct = default);
        Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetPendingNoticesAsync(CancellationToken ct = default);
        Task<FRNESummary> GetEngineSummaryAsync(CancellationToken ct = default);
        Task<ForceReleaseNoticeResult> GenerateForceReleaseNoticeAsync(ForceReleaseNoticeRequest request, CancellationToken ct = default);
        Task<ForceReleaseResult> GenerateNoticeForBankAsync(string bankName, CancellationToken ct = default);
        Task<ForceReleaseNoticeResult> GenerateNoticeForBankAsync(string eventId, string bankName, CancellationToken ct = default);
        Task<ForceReleaseNoticeResult> GenerateNoticeForBankAsync(Guid eventId, string bankName, CancellationToken ct = default);
        Task<List<ForceReleaseResult>> GenerateBulkNoticesAsync(List<string> eventIds, CancellationToken ct = default);
        Task<ForceReleaseResult> GenerateBulkNoticesAsync(List<Guid> eventIds, CancellationToken ct = default);
        Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesAsync(string? eventId, CancellationToken ct = default);
        Task<ForceReleaseNoticeSummary> GetNoticeSummaryAsync(CancellationToken ct = default);
    }

    public class ForceReleaseNoticeEngineService : IForceReleaseNoticeEngineService
    {
        private readonly ILogger<ForceReleaseNoticeEngineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        private static readonly Dictionary<string, BankNoticeConfig> BankConfigs = new()
        {
            ["FNB"] = new BankNoticeConfig { FullName = "First National Bank", Country = "ZA", Swift = "FIABORJX", EscalationPath = "Treasury Ops → Compliance → Legal → SARB" },
            ["CAPITEC"] = new BankNoticeConfig { FullName = "Capitec Bank", Country = "ZA", Swift = "CABORJX", EscalationPath = "Operations → Compliance → Legal → SARB" },
            ["ABSA"] = new BankNoticeConfig { FullName = "ABSA Bank", Country = "ZA", Swift = "ABSAZAJJ", EscalationPath = "Treasury → Compliance → Legal → SARB" },
            ["NEDBANK"] = new BankNoticeConfig { FullName = "Nedbank", Country = "ZA", Swift = "NEDSZAJJ", EscalationPath = "Treasury → Compliance → Legal → SARB" },
            ["HSBC"] = new BankNoticeConfig { FullName = "HSBC", Country = "UK", Swift = "MIDLGB2L", EscalationPath = "Treasury → Compliance → Legal → FCA" },
            ["BARCLAYS"] = new BankNoticeConfig { FullName = "Barclays Bank", Country = "UK", Swift = "BABORJX", EscalationPath = "Treasury → Compliance → Legal → FCA" },
            ["LLOYDS"] = new BankNoticeConfig { FullName = "Lloyds Bank", Country = "UK", Swift = "LOYDGB2L", EscalationPath = "Treasury → Compliance → Legal → FCA" },
            ["QNB"] = new BankNoticeConfig { FullName = "Qatar National Bank", Country = "QA", Swift = "QNBAQAQA", EscalationPath = "Treasury → Compliance → Legal → QCB" },
            ["CITI"] = new BankNoticeConfig { FullName = "Citibank", Country = "US", Swift = "CITIUS33", EscalationPath = "Treasury → Compliance → Legal → FED" },
            ["BOFA"] = new BankNoticeConfig { FullName = "Bank of America", Country = "US", Swift = "BOFAUS3N", EscalationPath = "Treasury → Compliance → Legal → FED" },
            ["JPM"] = new BankNoticeConfig { FullName = "JPMorgan Chase", Country = "US", Swift = "CHASUS33", EscalationPath = "Treasury → Compliance → Legal → FED" },
            ["ABN_AMRO"] = new BankNoticeConfig { FullName = "ABN AMRO", Country = "NL", Swift = "ABNANL2A", EscalationPath = "Treasury → Compliance → Legal → ECB" },
            ["DEUTSCHE"] = new BankNoticeConfig { FullName = "Deutsche Bank", Country = "DE", Swift = "DEUTDEFF", EscalationPath = "Treasury → Compliance → Legal → BaFin" }
        };

        public ForceReleaseNoticeEngineService(ILogger<ForceReleaseNoticeEngineService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<ForceReleaseResult> GenerateNoticeAsync(ForceReleaseInput input, CancellationToken ct = default)
        {
            var operationId = $"FRNE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("FRNE_V7.7.7: Generating force release notice - EventId={EventId}, Bank={Bank}", input.EventId, input.BankName);

            try
            {
                var bankKey = input.BankName?.ToUpperInvariant().Replace(" ", "_") ?? "UNKNOWN";
                var config = BankConfigs.GetValueOrDefault(bankKey) ?? new BankNoticeConfig { FullName = input.BankName ?? "Unknown Bank", Country = "UNKNOWN", Swift = "UNKNOWN", EscalationPath = "Treasury → Compliance → Legal → Regulator" };

                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == input.EventId, ct);
                var bankAcks = await _dbContext.SettlementAuthorityBankAcks.Where(a => a.EventId == input.EventId).ToListAsync(ct);

                var noticeContent = new ForceReleaseNoticeContent
                {
                    NoticeId = Guid.NewGuid().ToString(),
                    EventId = input.EventId ?? Guid.NewGuid().ToString(),
                    KoreId = settlementEvent?.KoreId ?? _koreIdService.GenerateSettlementKoreId(),
                    BankName = config.FullName,
                    BankSwift = config.Swift,
                    Country = config.Country,
                    GeneratedAt = DateTime.UtcNow,
                    Deadline = DateTime.UtcNow.AddHours(input.DeadlineHours ?? 24),
                    Amount = settlementEvent?.Amount ?? input.Amount ?? 0,
                    Currency = settlementEvent?.Currency ?? input.Currency ?? "ZAR",
                    AckReferences = bankAcks.Select(a => a.AckReference ?? a.AckId).ToList(),
                    SlaBreachDescription = GenerateSlaBreachDescription(settlementEvent),
                    DemandedActions = GenerateDemandedActions(config),
                    EscalationPath = config.EscalationPath,
                    LegalBasis = "Settlement Authority assertion - ACK = Settlement finality",
                    Authority = "KORENET_SETTLEMENT_AUTHORITY_V7.7.7"
                };

                var notice = new SettlementAuthorityForceReleaseNoticeEntity
                {
                    NoticeId = noticeContent.NoticeId,
                    EventId = noticeContent.EventId,
                    KoreId = noticeContent.KoreId,
                    UETR = settlementEvent?.UETR,
                    BankName = config.FullName,
                    BankSwift = config.Swift,
                    BankCode = bankKey,
                    NoticeType = "FORCE_RELEASE",
                    NoticeStatus = "GENERATED",
                    Amount = noticeContent.Amount,
                    Currency = noticeContent.Currency,
                    Deadline = noticeContent.Deadline,
                    DemandedActions = string.Join("; ", noticeContent.DemandedActions),
                    EscalationPath = config.EscalationPath,
                    NoticeContentJson = JsonSerializer.Serialize(noticeContent),
                    GeneratedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "FRNE_V7.7.7"
                };
                notice.NoticeHash = ComputeHash($"{notice.NoticeId}|{notice.EventId}|{notice.BankName}|{DateTime.UtcNow:O}");

                _dbContext.SettlementAuthorityForceReleaseNotices.Add(notice);
                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("FRNE_NoticeGenerated", new { operationId, noticeId = notice.NoticeId, bank = config.FullName, timestamp = DateTime.UtcNow });

                return new ForceReleaseResult { OperationId = operationId, NoticeId = notice.NoticeId, Success = true, BankName = config.FullName, Deadline = notice.Deadline };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FRNE_V7.7.7: Failed to generate force release notice");
                return new ForceReleaseResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<ForceReleaseResult> GenerateNoticeForEventAsync(string eventId, string bankName, CancellationToken ct = default)
        {
            return await GenerateNoticeAsync(new ForceReleaseInput { EventId = eventId, BankName = bankName }, ct);
        }

        public async Task<ForceReleaseResult> MarkNoticeDeliveredAsync(string noticeId, CancellationToken ct = default)
        {
            var operationId = $"FRNE-DELIVER-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var notice = await _dbContext.SettlementAuthorityForceReleaseNotices.FirstOrDefaultAsync(n => n.NoticeId == noticeId, ct);
                if (notice == null) return new ForceReleaseResult { OperationId = operationId, Success = false, Error = $"Notice not found: {noticeId}" };

                notice.NoticeStatus = "DELIVERED";
                notice.SentAt = DateTime.UtcNow;
                notice.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("FRNE_NoticeDelivered", new { operationId, noticeId, timestamp = DateTime.UtcNow });
                return new ForceReleaseResult { OperationId = operationId, NoticeId = noticeId, Success = true, Message = "Notice marked as delivered" };
            }
            catch (Exception ex) { return new ForceReleaseResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesByEventAsync(string eventId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityForceReleaseNotices.Where(n => n.EventId == eventId).OrderByDescending(n => n.GeneratedAt).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesByBankAsync(string bankName, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityForceReleaseNotices.Where(n => n.BankName == bankName).OrderByDescending(n => n.GeneratedAt).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetPendingNoticesAsync(CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityForceReleaseNotices.Where(n => n.NoticeStatus == "GENERATED").OrderBy(n => n.Deadline).ToListAsync(ct);
        }

        public async Task<FRNESummary> GetEngineSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var notices = await _dbContext.SettlementAuthorityForceReleaseNotices.ToListAsync(ct);
                var now = DateTime.UtcNow;
                return new FRNESummary
                {
                    GeneratedAt = now,
                    TotalNotices = notices.Count,
                    PendingNotices = notices.Count(n => n.NoticeStatus == "GENERATED"),
                    DeliveredNotices = notices.Count(n => n.NoticeStatus == "DELIVERED"),
                    OverdueNotices = notices.Count(n => n.NoticeStatus == "GENERATED" && n.Deadline < now),
                    BankBreakdown = notices.GroupBy(n => n.BankName).ToDictionary(g => g.Key, g => g.Count()),
                    TotalAmount = notices.Sum(n => n.Amount ?? 0)
                };
            }
            catch (Exception ex) { return new FRNESummary { Error = ex.Message }; }
        }

        public async Task<ForceReleaseNoticeResult> GenerateForceReleaseNoticeAsync(ForceReleaseNoticeRequest request, CancellationToken ct = default)
        {
            var operationId = $"FRNE-REQ-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await GenerateNoticeAsync(new ForceReleaseInput
                {
                    EventId = request.EventId,
                    BankName = request.BankName ?? request.TargetBank,
                    Amount = request.Amount,
                    Currency = request.Currency
                }, ct);

                return new ForceReleaseNoticeResult
                {
                    OperationId = operationId,
                    NoticeId = result.NoticeId,
                    EventId = request.EventId,
                    KoreId = request.KoreId,
                    Success = result.Success,
                    NoticeStatus = result.Success ? "GENERATED" : "FAILED",
                    NoticeReference = result.NoticeId,
                    IssuedAt = DateTime.UtcNow,
                    Deadline = result.Deadline,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new ForceReleaseNoticeResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<ForceReleaseResult> GenerateNoticeForBankAsync(string bankName, CancellationToken ct = default)
        {
            var operationId = $"FRNE-BANK-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var events = await _dbContext.SettlementAuthorityEvents.Where(e => e.SourceBank == bankName && e.BankAckReceived && !e.InternallyPosted).ToListAsync(ct);
                if (!events.Any()) return new ForceReleaseResult { OperationId = operationId, Success = true, Message = $"No pending events for bank: {bankName}" };

                var firstEvent = events.First();
                return await GenerateNoticeAsync(new ForceReleaseInput { EventId = firstEvent.EventId, BankName = bankName }, ct);
            }
            catch (Exception ex) { return new ForceReleaseResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<ForceReleaseNoticeResult> GenerateNoticeForBankAsync(string eventId, string bankName, CancellationToken ct = default)
        {
            var operationId = $"FRNE-BANK-EVT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var result = await GenerateNoticeAsync(new ForceReleaseInput { EventId = eventId, BankName = bankName }, ct);
                return new ForceReleaseNoticeResult
                {
                    OperationId = operationId,
                    NoticeId = result.NoticeId,
                    EventId = eventId,
                    Success = result.Success,
                    NoticeStatus = result.Success ? "GENERATED" : "FAILED",
                    NoticeReference = result.NoticeId,
                    IssuedAt = DateTime.UtcNow,
                    Deadline = result.Deadline,
                    Message = result.Message,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new ForceReleaseNoticeResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<ForceReleaseResult>> GenerateBulkNoticesAsync(List<string> eventIds, CancellationToken ct = default)
        {
            var results = new List<ForceReleaseResult>();
            foreach (var eventId in eventIds)
            {
                var evt = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (evt != null)
                {
                    var result = await GenerateNoticeAsync(new ForceReleaseInput { EventId = eventId, BankName = evt.SourceBank }, ct);
                    results.Add(result);
                }
            }
            return results;
        }

        public async Task<ForceReleaseNoticeResult> GenerateNoticeForBankAsync(Guid eventId, string bankName, CancellationToken ct = default)
        {
            return await GenerateNoticeForBankAsync(eventId.ToString(), bankName, ct);
        }

        public async Task<ForceReleaseResult> GenerateBulkNoticesAsync(List<Guid> eventIds, CancellationToken ct = default)
        {
            var operationId = $"FRN-BULK-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var results = new List<ForceReleaseResult>();
            foreach (var eventId in eventIds)
            {
                var evt = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId.ToString(), ct);
                if (evt != null)
                {
                    var result = await GenerateNoticeAsync(new ForceReleaseInput { EventId = eventId.ToString(), BankName = evt.SourceBank }, ct);
                    results.Add(result);
                }
            }
            return new ForceReleaseResult { OperationId = operationId, Success = true, Message = $"Generated {results.Count} notices" };
        }

        public async Task<List<SettlementAuthorityForceReleaseNoticeEntity>> GetNoticesAsync(string? eventId, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityForceReleaseNotices.AsQueryable();
            if (!string.IsNullOrEmpty(eventId))
                query = query.Where(n => n.EventId == eventId);
            return await query.OrderByDescending(n => n.GeneratedAt).ToListAsync(ct);
        }

        public async Task<ForceReleaseNoticeSummary> GetNoticeSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var notices = await _dbContext.SettlementAuthorityForceReleaseNotices.ToListAsync(ct);
                var now = DateTime.UtcNow;
                return new ForceReleaseNoticeSummary
                {
                    GeneratedAt = now,
                    TotalNotices = notices.Count,
                    IssuedCount = notices.Count(n => n.NoticeStatus == "GENERATED" || n.NoticeStatus == "DELIVERED"),
                    AcknowledgedCount = notices.Count(n => n.NoticeStatus == "ACKNOWLEDGED"),
                    ExpiredCount = notices.Count(n => n.NoticeStatus == "GENERATED" && n.Deadline < now),
                    ComplianceAchievedCount = notices.Count(n => n.NoticeStatus == "COMPLIED"),
                    TotalNoticeAmount = notices.Sum(n => n.Amount ?? 0),
                    Currency = "ZAR",
                    NoticesByBank = notices.GroupBy(n => n.BankName).Select(g => new NoticeSummaryItem { Category = g.Key, Count = g.Count(), TotalAmount = g.Sum(n => n.Amount ?? 0) }).ToList(),
                    NoticesByStatus = notices.GroupBy(n => n.NoticeStatus).Select(g => new NoticeSummaryItem { Category = g.Key, Count = g.Count(), TotalAmount = g.Sum(n => n.Amount ?? 0) }).ToList()
                };
            }
            catch (Exception ex) { return new ForceReleaseNoticeSummary { Error = ex.Message }; }
        }

        private string GenerateSlaBreachDescription(SettlementAuthorityEventEntity? evt)
        {
            if (evt == null) return "Settlement event details unavailable";
            var breachMinutes = evt.SlaBreachMinutes ?? 0;
            return $"SLA breach detected. Bank ACK received but posting not completed. Breach duration: {breachMinutes} minutes. Status: {evt.SlaStatus ?? "UNKNOWN"}";
        }

        private List<string> GenerateDemandedActions(BankNoticeConfig config)
        {
            return new List<string>
            {
                "Immediately release funds to beneficiary account",
                "Provide written confirmation of posting within 4 hours",
                "Explain any holds or delays with supporting documentation",
                "Confirm compliance with settlement finality obligations",
                $"Escalate to {config.EscalationPath} if not resolved within deadline"
            };
        }

        private string ComputeHash(string content) { using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class BankNoticeConfig { public string FullName { get; set; } = string.Empty; public string Country { get; set; } = string.Empty; public string Swift { get; set; } = string.Empty; public string EscalationPath { get; set; } = string.Empty; }
    public class ForceReleaseInput { public string? EventId { get; set; } public string? BankName { get; set; } public decimal? Amount { get; set; } public string? Currency { get; set; } public int? DeadlineHours { get; set; } }
    public class ForceReleaseResult { public string? OperationId { get; set; } public string? NoticeId { get; set; } public bool Success { get; set; } public string? BankName { get; set; } public DateTime? Deadline { get; set; } public string? Message { get; set; } public string? Error { get; set; } }
    public class ForceReleaseNoticeContent { public string? NoticeId { get; set; } public string? EventId { get; set; } public string? KoreId { get; set; } public string? BankName { get; set; } public string? BankSwift { get; set; } public string? Country { get; set; } public DateTime GeneratedAt { get; set; } public DateTime Deadline { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public List<string> AckReferences { get; set; } = new(); public string? SlaBreachDescription { get; set; } public List<string> DemandedActions { get; set; } = new(); public string? EscalationPath { get; set; } public string? LegalBasis { get; set; } public string? Authority { get; set; } }
    public class FRNESummary { public DateTime GeneratedAt { get; set; } public int TotalNotices { get; set; } public int PendingNotices { get; set; } public int DeliveredNotices { get; set; } public int OverdueNotices { get; set; } public Dictionary<string, int> BankBreakdown { get; set; } = new(); public decimal TotalAmount { get; set; } public string? Error { get; set; } }
}

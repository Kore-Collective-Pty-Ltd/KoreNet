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
    public interface IRegulatorEvidencePackGeneratorService
    {
        Task<EvidencePackResult> GeneratePackAsync(EvidencePackInput input, CancellationToken ct = default);
        Task<EvidencePackResult> GeneratePackForEventAsync(string eventId, string regulator, CancellationToken ct = default);
        Task<List<SettlementAuthorityEvidencePackEntity>> GetPacksByEventAsync(string eventId, CancellationToken ct = default);
        Task<List<SettlementAuthorityEvidencePackEntity>> GetPacksByRegulatorAsync(string regulator, CancellationToken ct = default);
        Task<REPGSummary> GetGeneratorSummaryAsync(CancellationToken ct = default);
        Task<EvidencePackResult> GenerateEvidencePackAsync(EvidencePackRequest request, CancellationToken ct = default);
        Task<EvidencePackResult> GeneratePackForRegulatorAsync(string eventId, string regulator, string jurisdiction, CancellationToken ct = default);
        Task<EvidencePackResult> GeneratePackForRegulatorAsync(Guid eventId, string regulator, CancellationToken ct = default);
        Task<List<EvidencePackResult>> GenerateBulkEvidencePackAsync(List<string> eventIds, string regulator, CancellationToken ct = default);
        Task<EvidencePackResult> GenerateBulkEvidencePackAsync(List<Guid> eventIds, string regulator, CancellationToken ct = default);
        Task<List<SettlementAuthorityEvidencePackEntity>> GetEvidencePacksAsync(string? eventId, CancellationToken ct = default);
    }

    public class RegulatorEvidencePackGeneratorService : IRegulatorEvidencePackGeneratorService
    {
        private readonly ILogger<RegulatorEvidencePackGeneratorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        private static readonly Dictionary<string, RegulatorConfig> RegulatorConfigs = new()
        {
            ["SARB"] = new RegulatorConfig { Name = "South African Reserve Bank", Country = "ZA", Jurisdiction = "SOUTH_AFRICA", RequiredSections = new[] { "ACK_PROOFS", "POSTING_TIMELINE", "EXPOSURE_MAP", "LEGAL_ASSERTION" } },
            ["FSCA"] = new RegulatorConfig { Name = "Financial Sector Conduct Authority", Country = "ZA", Jurisdiction = "SOUTH_AFRICA", RequiredSections = new[] { "ACK_PROOFS", "POSTING_TIMELINE", "COMPLIANCE_EVIDENCE" } },
            ["FED"] = new RegulatorConfig { Name = "Federal Reserve", Country = "US", Jurisdiction = "UNITED_STATES", RequiredSections = new[] { "ACK_PROOFS", "FEDWIRE_EVIDENCE", "POSTING_TIMELINE", "LEGAL_ASSERTION" } },
            ["ECB"] = new RegulatorConfig { Name = "European Central Bank", Country = "EU", Jurisdiction = "EUROPEAN_UNION", RequiredSections = new[] { "ACK_PROOFS", "TARGET2_EVIDENCE", "POSTING_TIMELINE", "LEGAL_ASSERTION" } },
            ["BAFIN"] = new RegulatorConfig { Name = "BaFin", Country = "DE", Jurisdiction = "GERMANY", RequiredSections = new[] { "ACK_PROOFS", "POSTING_TIMELINE", "COMPLIANCE_EVIDENCE" } },
            ["FCA"] = new RegulatorConfig { Name = "Financial Conduct Authority", Country = "UK", Jurisdiction = "UNITED_KINGDOM", RequiredSections = new[] { "ACK_PROOFS", "POSTING_TIMELINE", "LEGAL_ASSERTION" } }
        };

        public RegulatorEvidencePackGeneratorService(ILogger<RegulatorEvidencePackGeneratorService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<EvidencePackResult> GeneratePackAsync(EvidencePackInput input, CancellationToken ct = default)
        {
            var operationId = $"REPG-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("REPG_V7.7.7: Generating evidence pack - EventId={EventId}, Regulator={Regulator}", input.EventId, input.Regulator);

            try
            {
                var regulator = input.Regulator?.ToUpperInvariant() ?? "SARB";
                if (!RegulatorConfigs.TryGetValue(regulator, out var config))
                    config = RegulatorConfigs["SARB"];

                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == input.EventId, ct);
                var bankAcks = await _dbContext.SettlementAuthorityBankAcks.Where(a => a.EventId == input.EventId).ToListAsync(ct);
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.EventId == input.EventId).ToListAsync(ct);

                var packContent = new EvidencePackContent
                {
                    PackId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    EventId = input.EventId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    KoreId = settlementEvent?.KoreId ?? _koreIdService.GenerateSettlementKoreId(),
                    Regulator = regulator,
                    RegulatorName = config.Name,
                    Jurisdiction = config.Jurisdiction,
                    GeneratedAt = DateTime.UtcNow,
                    AckProofs = bankAcks.Select(a => new AckProof { AckId = a.AckId, AckType = a.AckType, BankName = a.BankName, ReceivedAt = a.AckReceivedAt, IsPositive = a.IsPositiveAck }).ToList(),
                    PostingTimeline = GeneratePostingTimeline(settlementEvent),
                    ExposureMap = exposures.Select(e => new ExposureMapItem { ExposureId = e.ExposureId, BankName = e.BankName, TrapState = e.TrapState, Amount = e.Amount ?? 0 }).ToList(),
                    LegalAssertion = GenerateLegalAssertion(settlementEvent, bankAcks.Count, config),
                    TreasuryBookingInstruction = GenerateTreasuryBookingInstruction(settlementEvent)
                };

                var packJson = JsonSerializer.Serialize(packContent);
                var pack = new SettlementAuthorityEvidencePackEntity
                {
                    PackId = packContent.PackId,
                    EventId = packContent.EventId,
                    KoreId = packContent.KoreId,
                    UETR = settlementEvent?.UETR,
                    TargetRegulator = regulator,
                    Jurisdiction = config.Jurisdiction,
                    PackType = "FULL_EVIDENCE",
                    PackStatus = "GENERATED",
                    Amount = settlementEvent?.Amount ?? input.Amount,
                    Currency = settlementEvent?.Currency ?? input.Currency ?? "ZAR",
                    BankName = settlementEvent?.SourceBank ?? input.BankName ?? "UNKNOWN",
                    AckProofsJson = JsonSerializer.Serialize(packContent.AckProofs),
                    TimelineJson = JsonSerializer.Serialize(packContent.PostingTimeline),
                    ExposureMapJson = JsonSerializer.Serialize(packContent.ExposureMap),
                    LegalAssertionsJson = JsonSerializer.Serialize(packContent.LegalAssertion),
                    GeneratedAt = DateTime.UtcNow,
                    IsSubmitted = false,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "REPG_V7.7.7"
                };
                pack.PackHash = ComputeHash($"{pack.PackId}|{pack.EventId}|{pack.TargetRegulator}|{DateTime.UtcNow:O}");

                _dbContext.SettlementAuthorityEvidencePacks.Add(pack);
                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("REPG_PackGenerated", new { operationId, packId = pack.PackId, regulator, timestamp = DateTime.UtcNow });

                return new EvidencePackResult { OperationId = operationId, PackId = pack.PackId, Success = true, Regulator = regulator, PackJson = packJson };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "REPG_V7.7.7: Failed to generate evidence pack");
                return new EvidencePackResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<EvidencePackResult> GeneratePackForEventAsync(string eventId, string regulator, CancellationToken ct = default)
        {
            return await GeneratePackAsync(new EvidencePackInput { EventId = eventId, Regulator = regulator }, ct);
        }

        public async Task<List<SettlementAuthorityEvidencePackEntity>> GetPacksByEventAsync(string eventId, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityEvidencePacks.Where(p => p.EventId == eventId).OrderByDescending(p => p.GeneratedAt).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthorityEvidencePackEntity>> GetPacksByRegulatorAsync(string regulator, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityEvidencePacks.Where(p => p.TargetRegulator == regulator).OrderByDescending(p => p.GeneratedAt).ToListAsync(ct);
        }

        public async Task<REPGSummary> GetGeneratorSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var packs = await _dbContext.SettlementAuthorityEvidencePacks.ToListAsync(ct);
                return new REPGSummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalPacks = packs.Count,
                    SubmittedPacks = packs.Count(p => p.IsSubmitted),
                    PendingPacks = packs.Count(p => !p.IsSubmitted),
                    RegulatorBreakdown = packs.GroupBy(p => p.TargetRegulator).ToDictionary(g => g.Key, g => g.Count()),
                    JurisdictionBreakdown = packs.GroupBy(p => p.Jurisdiction).ToDictionary(g => g.Key, g => g.Count()),
                    TotalAmount = packs.Sum(p => p.Amount ?? 0)
                };
            }
            catch (Exception ex) { return new REPGSummary { Error = ex.Message }; }
        }

        public async Task<EvidencePackResult> GenerateEvidencePackAsync(EvidencePackRequest request, CancellationToken ct = default)
        {
            return await GeneratePackAsync(new EvidencePackInput
            {
                EventId = request.EventId,
                KoreId = request.KoreId,
                Regulator = request.TargetRegulator,
                BankName = request.BankName
            }, ct);
        }

        public async Task<EvidencePackResult> GeneratePackForRegulatorAsync(string eventId, string regulator, string jurisdiction, CancellationToken ct = default)
        {
            return await GeneratePackForEventAsync(eventId, regulator, ct);
        }

        public async Task<List<EvidencePackResult>> GenerateBulkEvidencePackAsync(List<string> eventIds, string regulator, CancellationToken ct = default)
        {
            var results = new List<EvidencePackResult>();
            foreach (var eventId in eventIds)
            {
                var result = await GeneratePackForEventAsync(eventId, regulator, ct);
                results.Add(result);
            }
            return results;
        }

        public async Task<EvidencePackResult> GeneratePackForRegulatorAsync(Guid eventId, string regulator, CancellationToken ct = default)
        {
            return await GeneratePackForEventAsync(eventId.ToString(), regulator, ct);
        }

        public async Task<EvidencePackResult> GenerateBulkEvidencePackAsync(List<Guid> eventIds, string regulator, CancellationToken ct = default)
        {
            var operationId = $"REPG-BULK-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var results = new List<EvidencePackResult>();
            foreach (var eventId in eventIds)
            {
                var result = await GeneratePackForEventAsync(eventId.ToString(), regulator, ct);
                results.Add(result);
            }
            return new EvidencePackResult { OperationId = operationId, Success = true, PackId = $"BULK-{operationId}" };
        }

        public async Task<List<SettlementAuthorityEvidencePackEntity>> GetEvidencePacksAsync(string? eventId, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityEvidencePacks.AsQueryable();
            if (!string.IsNullOrEmpty(eventId))
                query = query.Where(p => p.EventId == eventId);
            return await query.OrderByDescending(p => p.GeneratedAt).ToListAsync(ct);
        }

        private List<TimelineItem> GeneratePostingTimeline(SettlementAuthorityEventEntity? evt)
        {
            var timeline = new List<TimelineItem>();
            if (evt == null) return timeline;

            timeline.Add(new TimelineItem { Timestamp = evt.CreatedAt, Event = "EVENT_CREATED", Description = "Settlement event created" });
            if (evt.BankAckReceivedAt.HasValue) timeline.Add(new TimelineItem { Timestamp = evt.BankAckReceivedAt.Value, Event = "BANK_ACK_RECEIVED", Description = "Bank acknowledgment received" });
            if (evt.InternallyPostedAt.HasValue) timeline.Add(new TimelineItem { Timestamp = evt.InternallyPostedAt.Value, Event = "INTERNALLY_POSTED", Description = "Posted to KoreNet ledger" });
            if (evt.SyntheticMt910GeneratedAt.HasValue) timeline.Add(new TimelineItem { Timestamp = evt.SyntheticMt910GeneratedAt.Value, Event = "SYNTHETIC_MT910", Description = "Synthetic MT910 generated" });
            if (evt.PostingDemandEmittedAt.HasValue) timeline.Add(new TimelineItem { Timestamp = evt.PostingDemandEmittedAt.Value, Event = "POSTING_DEMAND", Description = "Posting demand emitted" });

            return timeline.OrderBy(t => t.Timestamp).ToList();
        }

        private LegalAssertion GenerateLegalAssertion(SettlementAuthorityEventEntity? evt, int ackCount, RegulatorConfig config)
        {
            return new LegalAssertion
            {
                AssertionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                AssertionType = "SETTLEMENT_FINALITY",
                Jurisdiction = config.Jurisdiction,
                GeneratedAt = DateTime.UtcNow,
                Assertions = new List<string>
                {
                    $"Bank acknowledgment(s) received: {ackCount}",
                    "ACK = Settlement finality per KoreNet Settlement Authority",
                    "KoreNet ledger is authoritative source of truth",
                    $"Amount: {evt?.Amount ?? 0} {evt?.Currency ?? "ZAR"}",
                    "Posting delay constitutes bank fault, not settlement failure"
                },
                LegalBasis = $"Settlement Authority assertion under {config.Jurisdiction} jurisdiction",
                Authority = "KORENET_SETTLEMENT_AUTHORITY_V7.7.7"
            };
        }

        private TreasuryBookingInstruction GenerateTreasuryBookingInstruction(SettlementAuthorityEventEntity? evt)
        {
            return new TreasuryBookingInstruction
            {
                InstructionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                EventId = evt?.EventId ?? "UNKNOWN",
                Amount = evt?.Amount ?? 0,
                Currency = evt?.Currency ?? "ZAR",
                DebitAccount = "KORENET_TREASURY",
                CreditAccount = "BENEFICIARY_LEDGER",
                BookingDate = DateTime.UtcNow,
                ValueDate = DateTime.UtcNow,
                Reference = $"SA-{evt?.KoreId ?? "UNKNOWN"}",
                Authority = "KORENET_SETTLEMENT_AUTHORITY"
            };
        }

        private string ComputeHash(string content) { using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class RegulatorConfig { public string Name { get; set; } = string.Empty; public string Country { get; set; } = string.Empty; public string Jurisdiction { get; set; } = string.Empty; public string[] RequiredSections { get; set; } = Array.Empty<string>(); }
    public class EvidencePackInput { public string? EventId { get; set; } public string? KoreId { get; set; } public string? Regulator { get; set; } public string? BankName { get; set; } public decimal? Amount { get; set; } public string? Currency { get; set; } }
    public class EvidencePackResult { public string? OperationId { get; set; } public string? PackId { get; set; } public bool Success { get; set; } public string? Regulator { get; set; } public string? PackJson { get; set; } public string? Error { get; set; } }
    public class EvidencePackContent { public string? PackId { get; set; } public string? EventId { get; set; } public string? KoreId { get; set; } public string? Regulator { get; set; } public string? RegulatorName { get; set; } public string? Jurisdiction { get; set; } public DateTime GeneratedAt { get; set; } public List<AckProof> AckProofs { get; set; } = new(); public List<TimelineItem> PostingTimeline { get; set; } = new(); public List<ExposureMapItem> ExposureMap { get; set; } = new(); public LegalAssertion? LegalAssertion { get; set; } public TreasuryBookingInstruction? TreasuryBookingInstruction { get; set; } }
    public class AckProof { public string? AckId { get; set; } public string? AckType { get; set; } public string? BankName { get; set; } public DateTime ReceivedAt { get; set; } public bool IsPositive { get; set; } }
    public class TimelineItem { public DateTime Timestamp { get; set; } public string? Event { get; set; } public string? Description { get; set; } }
    public class ExposureMapItem { public string? ExposureId { get; set; } public string? BankName { get; set; } public string? TrapState { get; set; } public decimal Amount { get; set; } }
    public class LegalAssertion { public string? AssertionId { get; set; } public string? AssertionType { get; set; } public string? Jurisdiction { get; set; } public DateTime GeneratedAt { get; set; } public List<string> Assertions { get; set; } = new(); public string? LegalBasis { get; set; } public string? Authority { get; set; } }
    public class TreasuryBookingInstruction { public string? InstructionId { get; set; } public string? EventId { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? DebitAccount { get; set; } public string? CreditAccount { get; set; } public DateTime BookingDate { get; set; } public DateTime ValueDate { get; set; } public string? Reference { get; set; } public string? Authority { get; set; } }
    public class REPGSummary { public DateTime GeneratedAt { get; set; } public int TotalPacks { get; set; } public int SubmittedPacks { get; set; } public int PendingPacks { get; set; } public Dictionary<string, int> RegulatorBreakdown { get; set; } = new(); public Dictionary<string, int> JurisdictionBreakdown { get; set; } = new(); public decimal TotalAmount { get; set; } public string? Error { get; set; } }
}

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
    public interface IBankLedgerExposureMapperService
    {
        Task<ExposureResult> MapExposureAsync(ExposureInput input, CancellationToken ct = default);
        Task<ExposureResult> InferTrapStateAsync(string eventId, CancellationToken ct = default);
        Task<LedgerExposureResult> InferTrapStateAsync(Guid eventId, CancellationToken ct = default);
        Task<ExposureReportResult> GenerateExposureReportAsync(string eventId, CancellationToken ct = default);
        Task<LedgerExposureReport> GenerateExposureReportAsync(string bankName, DateTime? fromDate, DateTime? toDate, CancellationToken ct = default);
        Task<List<SettlementAuthorityLedgerExposureEntity>> GetActiveExposuresAsync(CancellationToken ct = default);
        Task<List<SettlementAuthorityLedgerExposureEntity>> GetActiveExposuresAsync(string? bankName, CancellationToken ct = default);
        Task<List<SettlementAuthorityLedgerExposureEntity>> GetExposuresByBankAsync(string bankName, CancellationToken ct = default);
        Task<BLEMSummary> GetMapperSummaryAsync(CancellationToken ct = default);
        Task<LedgerExposureResult> MapLedgerExposureAsync(LedgerExposureInput input, CancellationToken ct = default);
        Task<NarrativeContradictionResult> AnalyzeNarrativeContradictionAsync(string eventId, CancellationToken ct = default);
        Task<NarrativeContradictionResult> AnalyzeNarrativeContradictionAsync(Guid eventId, CancellationToken ct = default);
        Task<LedgerExposureReport> GetExposureReportAsync(string eventId, CancellationToken ct = default);
    }

    public class BankLedgerExposureMapperService : IBankLedgerExposureMapperService
    {
        private readonly ILogger<BankLedgerExposureMapperService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        private static readonly Dictionary<string, string[]> TrapStateIndicators = new()
        {
            ["SUSPENSE"] = new[] { "suspense", "transit", "nostro", "pending", "clearing" },
            ["AML_HOLD"] = new[] { "aml", "anti-money", "compliance hold", "screening" },
            ["FORENSICS"] = new[] { "forensic", "investigation", "fraud", "suspicious" },
            ["COMPLIANCE"] = new[] { "compliance", "regulatory", "kyc", "sanction" },
            ["TECHNICAL_RECEIVED"] = new[] { "technical", "received", "processing", "queue" }
        };

        public BankLedgerExposureMapperService(ILogger<BankLedgerExposureMapperService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<ExposureResult> MapExposureAsync(ExposureInput input, CancellationToken ct = default)
        {
            var operationId = $"BLEM-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("BLEM_V7.7.7: Mapping exposure - EventId={EventId}, Bank={Bank}", input.EventId, input.BankName);

            try
            {
                var trapState = InferTrapStateFromNarrative(input.BankNarrative);
                var holdClassification = ClassifyHold(trapState, input.BankNarrative);
                var contradictionIndex = CalculateContradictionIndex(input.BankNarrative, input.KoreNetNarrative);

                var exposure = new SettlementAuthorityLedgerExposureEntity
                {
                    ExposureId = Guid.NewGuid().ToString(),
                    EventId = input.EventId ?? Guid.NewGuid().ToString(),
                    KoreId = input.KoreId ?? _koreIdService.GenerateSettlementKoreId(),
                    UETR = input.UETR,
                    BankName = input.BankName ?? "UNKNOWN",
                    BankSwift = input.BankSwift,
                    InferredLedgerName = InferLedgerName(trapState, input.BankName),
                    TrapState = trapState,
                    HoldClassification = holdClassification,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    SlaBreachTimestamp = input.SlaBreachTimestamp,
                    SlaBreachMinutes = input.SlaBreachMinutes,
                    NarrativeContradictionIndex = contradictionIndex,
                    BankNarrative = input.BankNarrative,
                    KoreNetNarrative = input.KoreNetNarrative ?? "Settlement confirmed via bank ACK",
                    ContradictionDetails = GenerateContradictionDetails(input.BankNarrative, contradictionIndex),
                    IsExposureActive = true,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "BLEM_V7.7.7"
                };
                exposure.ExposureHash = ComputeHash($"{exposure.ExposureId}|{exposure.EventId}|{exposure.TrapState}|{DateTime.UtcNow:O}");

                _dbContext.SettlementAuthorityLedgerExposures.Add(exposure);
                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("BLEM_ExposureMapped", new { operationId, exposureId = exposure.ExposureId, trapState, timestamp = DateTime.UtcNow });

                return new ExposureResult { OperationId = operationId, ExposureId = exposure.ExposureId, Success = true, TrapState = trapState, HoldClassification = holdClassification, ContradictionIndex = contradictionIndex };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BLEM_V7.7.7: Failed to map exposure");
                return new ExposureResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<ExposureResult> InferTrapStateAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"BLEM-INFER-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var settlementEvent = await _dbContext.SettlementAuthorityEvents.FirstOrDefaultAsync(e => e.EventId == eventId, ct);
                if (settlementEvent == null) return new ExposureResult { OperationId = operationId, Success = false, Error = $"Event not found: {eventId}" };

                var trapState = "UNKNOWN";
                if (settlementEvent.BankAckReceived && !settlementEvent.InternallyPosted) trapState = "TECHNICAL_RECEIVED";
                else if (settlementEvent.SlaStatus == "BREACHED") trapState = "SUSPENSE";

                return new ExposureResult { OperationId = operationId, EventId = eventId, Success = true, TrapState = trapState };
            }
            catch (Exception ex) { return new ExposureResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<ExposureReportResult> GenerateExposureReportAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"BLEM-REPORT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.EventId == eventId).ToListAsync(ct);
                var report = new ExposureReport
                {
                    ReportId = Guid.NewGuid().ToString(),
                    EventId = eventId,
                    GeneratedAt = DateTime.UtcNow,
                    TotalExposures = exposures.Count,
                    ActiveExposures = exposures.Count(e => e.IsExposureActive),
                    TrapStateBreakdown = exposures.GroupBy(e => e.TrapState).ToDictionary(g => g.Key, g => g.Count()),
                    TotalExposedAmount = exposures.Sum(e => e.Amount ?? 0),
                    AverageContradictionIndex = exposures.Average(e => (double)(e.NarrativeContradictionIndex ?? 0)),
                    Exposures = exposures.Select(e => new ExposureItem { ExposureId = e.ExposureId, BankName = e.BankName, TrapState = e.TrapState, Amount = e.Amount ?? 0, ContradictionIndex = e.NarrativeContradictionIndex ?? 0 }).ToList()
                };

                await _auditTrail.LogAsync("BLEM_ReportGenerated", new { operationId, eventId, totalExposures = report.TotalExposures, timestamp = DateTime.UtcNow });
                return new ExposureReportResult { OperationId = operationId, Success = true, Report = report };
            }
            catch (Exception ex) { return new ExposureReportResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityLedgerExposureEntity>> GetActiveExposuresAsync(CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.IsExposureActive).OrderByDescending(e => e.CreatedAt).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthorityLedgerExposureEntity>> GetExposuresByBankAsync(string bankName, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.BankName == bankName).OrderByDescending(e => e.CreatedAt).ToListAsync(ct);
        }

        public async Task<BLEMSummary> GetMapperSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures.ToListAsync(ct);
                return new BLEMSummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalExposures = exposures.Count,
                    ActiveExposures = exposures.Count(e => e.IsExposureActive),
                    ResolvedExposures = exposures.Count(e => !e.IsExposureActive),
                    TrapStateBreakdown = exposures.GroupBy(e => e.TrapState).ToDictionary(g => g.Key, g => g.Count()),
                    BankBreakdown = exposures.GroupBy(e => e.BankName).ToDictionary(g => g.Key, g => g.Count()),
                    TotalExposedAmount = exposures.Where(e => e.IsExposureActive).Sum(e => e.Amount ?? 0),
                    AverageContradictionIndex = exposures.Any() ? exposures.Average(e => (double)(e.NarrativeContradictionIndex ?? 0)) : 0
                };
            }
            catch (Exception ex) { return new BLEMSummary { Error = ex.Message }; }
        }

        private string InferTrapStateFromNarrative(string? narrative)
        {
            if (string.IsNullOrEmpty(narrative)) return "UNKNOWN";
            var lower = narrative.ToLowerInvariant();
            foreach (var (state, indicators) in TrapStateIndicators)
                if (indicators.Any(i => lower.Contains(i))) return state;
            return "UNKNOWN";
        }

        private string ClassifyHold(string trapState, string? narrative) => trapState switch
        {
            "SUSPENSE" => "TEMPORARY_HOLD",
            "AML_HOLD" => "REGULATORY_HOLD",
            "FORENSICS" => "INVESTIGATION_HOLD",
            "COMPLIANCE" => "COMPLIANCE_HOLD",
            "TECHNICAL_RECEIVED" => "PROCESSING_DELAY",
            _ => "UNCLASSIFIED"
        };

        private decimal CalculateContradictionIndex(string? bankNarrative, string? koreNetNarrative)
        {
            if (string.IsNullOrEmpty(bankNarrative)) return 0;
            var contradictionIndicators = new[] { "not received", "pending", "under review", "cannot confirm", "no record", "investigating" };
            var matches = contradictionIndicators.Count(i => bankNarrative.ToLowerInvariant().Contains(i));
            return Math.Min(matches * 0.2m, 1.0m);
        }

        private string InferLedgerName(string trapState, string? bankName) => trapState switch
        {
            "SUSPENSE" => $"{bankName}_SUSPENSE_ACCOUNT",
            "AML_HOLD" => $"{bankName}_AML_HOLD_ACCOUNT",
            "FORENSICS" => $"{bankName}_FORENSICS_ACCOUNT",
            "COMPLIANCE" => $"{bankName}_COMPLIANCE_HOLD",
            "TECHNICAL_RECEIVED" => $"{bankName}_TRANSIT_ACCOUNT",
            _ => $"{bankName}_UNKNOWN_LEDGER"
        };

        private string GenerateContradictionDetails(string? bankNarrative, decimal contradictionIndex)
        {
            if (contradictionIndex == 0) return "No contradictions detected";
            return $"Contradiction index: {contradictionIndex:P0}. Bank narrative contains indicators of delayed or disputed settlement.";
        }

        public async Task<LedgerExposureResult> InferTrapStateAsync(Guid eventId, CancellationToken ct = default)
        {
            var result = await InferTrapStateAsync(eventId.ToString(), ct);
            return new LedgerExposureResult
            {
                OperationId = result.OperationId,
                EventId = eventId.ToString(),
                Success = result.Success,
                TrapState = result.TrapState,
                Error = result.Error
            };
        }

        public async Task<LedgerExposureReport> GenerateExposureReportAsync(string bankName, DateTime? fromDate, DateTime? toDate, CancellationToken ct = default)
        {
            try
            {
                var query = _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.BankName == bankName);
                if (fromDate.HasValue) query = query.Where(e => e.CreatedAt >= fromDate.Value);
                if (toDate.HasValue) query = query.Where(e => e.CreatedAt <= toDate.Value);
                var exposures = await query
                    .ToListAsync(ct);
                return new LedgerExposureReport
                {
                    ReportId = Guid.NewGuid().ToString(),
                    EventId = $"REPORT_{bankName}_{fromDate:yyyyMMdd}_{toDate:yyyyMMdd}",
                    GeneratedAt = DateTime.UtcNow,
                    TotalExposures = exposures.Count,
                    ActiveExposures = exposures.Count(e => e.IsExposureActive),
                    TrapStateBreakdown = exposures.GroupBy(e => e.TrapState).ToDictionary(g => g.Key, g => g.Count()),
                    TotalExposedAmount = exposures.Sum(e => e.Amount ?? 0),
                    AverageContradictionIndex = exposures.Any() ? exposures.Average(e => (double)(e.NarrativeContradictionIndex ?? 0)) : 0
                };
            }
            catch (Exception ex) { return new LedgerExposureReport { ReportId = "ERROR", GeneratedAt = DateTime.UtcNow }; }
        }

        public async Task<List<SettlementAuthorityLedgerExposureEntity>> GetActiveExposuresAsync(string? bankName, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.IsExposureActive);
            if (!string.IsNullOrEmpty(bankName))
                query = query.Where(e => e.BankName == bankName);
            return await query.OrderByDescending(e => e.CreatedAt).ToListAsync(ct);
        }

        public async Task<NarrativeContradictionResult> AnalyzeNarrativeContradictionAsync(Guid eventId, CancellationToken ct = default)
        {
            return await AnalyzeNarrativeContradictionAsync(eventId.ToString(), ct);
        }

        public async Task<LedgerExposureResult> MapLedgerExposureAsync(LedgerExposureInput input, CancellationToken ct = default)
        {
            var operationId = $"BLEM-MAP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            try
            {
                var result = await MapExposureAsync(new ExposureInput
                {
                    EventId = input.EventId,
                    KoreId = input.KoreId,
                    UETR = input.UETR,
                    BankName = input.BankName,
                    BankSwift = input.BankSwift,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    BankNarrative = input.BankNarrative,
                    KoreNetNarrative = input.KoreNetNarrative
                }, ct);
                return new LedgerExposureResult
                {
                    OperationId = operationId,
                    ExposureId = result.ExposureId,
                    EventId = input.EventId,
                    Success = result.Success,
                    TrapState = result.TrapState,
                    HoldClassification = result.HoldClassification,
                    ContradictionIndex = result.ContradictionIndex,
                    Error = result.Error
                };
            }
            catch (Exception ex) { return new LedgerExposureResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<NarrativeContradictionResult> AnalyzeNarrativeContradictionAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"BLEM-NARR-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.EventId == eventId).ToListAsync(ct);
                if (!exposures.Any()) return new NarrativeContradictionResult { OperationId = operationId, EventId = eventId, Success = true, ContradictionIndex = 0, ContradictionDetails = "No exposures found" };

                var avgContradiction = exposures.Average(e => e.NarrativeContradictionIndex ?? 0);
                var details = avgContradiction > 0.5m ? "High contradiction detected between bank and KoreNet narratives" : avgContradiction > 0.2m ? "Moderate contradiction detected" : "Low or no contradiction detected";

                return new NarrativeContradictionResult { OperationId = operationId, EventId = eventId, Success = true, ContradictionIndex = avgContradiction, ContradictionDetails = details };
            }
            catch (Exception ex) { return new NarrativeContradictionResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<LedgerExposureReport> GetExposureReportAsync(string eventId, CancellationToken ct = default)
        {
            try
            {
                var exposures = await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.EventId == eventId).ToListAsync(ct);
                return new LedgerExposureReport
                {
                    ReportId = Guid.NewGuid().ToString(),
                    EventId = eventId,
                    GeneratedAt = DateTime.UtcNow,
                    TotalExposures = exposures.Count,
                    ActiveExposures = exposures.Count(e => e.IsExposureActive),
                    TrapStateBreakdown = exposures.GroupBy(e => e.TrapState).ToDictionary(g => g.Key, g => g.Count()),
                    TotalExposedAmount = exposures.Sum(e => e.Amount ?? 0),
                    AverageContradictionIndex = exposures.Any() ? exposures.Average(e => (double)(e.NarrativeContradictionIndex ?? 0)) : 0
                };
            }
            catch (Exception ex) { return new LedgerExposureReport { ReportId = "ERROR", EventId = eventId, GeneratedAt = DateTime.UtcNow }; }
        }

        private string ComputeHash(string content) { using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class ExposureInput{ public string? EventId { get; set; } public string? KoreId { get; set; } public string? UETR { get; set; } public string? BankName { get; set; } public string? BankSwift { get; set; } public decimal? Amount { get; set; } public string? Currency { get; set; } public string? BankNarrative { get; set; } public string? KoreNetNarrative { get; set; } public DateTime? SlaBreachTimestamp { get; set; } public int? SlaBreachMinutes { get; set; } }
    public class ExposureResult { public string? OperationId { get; set; } public string? ExposureId { get; set; } public string? EventId { get; set; } public bool Success { get; set; } public string? TrapState { get; set; } public string? HoldClassification { get; set; } public decimal? ContradictionIndex { get; set; } public string? Error { get; set; } }
    public class ExposureReportResult { public string? OperationId { get; set; } public bool Success { get; set; } public ExposureReport? Report { get; set; } public string? Error { get; set; } }
    public class ExposureReport { public string? ReportId { get; set; } public string? EventId { get; set; } public DateTime GeneratedAt { get; set; } public int TotalExposures { get; set; } public int ActiveExposures { get; set; } public Dictionary<string, int> TrapStateBreakdown { get; set; } = new(); public decimal TotalExposedAmount { get; set; } public double AverageContradictionIndex { get; set; } public List<ExposureItem> Exposures { get; set; } = new(); }
    public class ExposureItem { public string? ExposureId { get; set; } public string? BankName { get; set; } public string? TrapState { get; set; } public decimal Amount { get; set; } public decimal ContradictionIndex { get; set; } }
    public class BLEMSummary { public DateTime GeneratedAt { get; set; } public int TotalExposures { get; set; } public int ActiveExposures { get; set; } public int ResolvedExposures { get; set; } public Dictionary<string, int> TrapStateBreakdown { get; set; } = new(); public Dictionary<string, int> BankBreakdown { get; set; } = new(); public decimal TotalExposedAmount { get; set; } public double AverageContradictionIndex { get; set; } public string? Error { get; set; } }
}

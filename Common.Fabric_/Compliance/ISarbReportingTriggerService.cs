using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Compliance
{
    public interface ISarbReportingTriggerService
    {
        Task<SarbReportingResult> EvaluateTransactionAsync(SarbReportingTriggerRequest request, CancellationToken ct = default);
        Task<SarbCTRResult> GenerateCTRAsync(SarbCTRRequest request, CancellationToken ct = default);
        Task<SarbSTRResult> GenerateSTRAsync(SarbSTRRequest request, CancellationToken ct = default);
        Task<SarbLargeTransactionResult> DetectLargeValueTransactionAsync(decimal amount, string currency, string entityId, CancellationToken ct = default);
        Task<List<SarbReportingResult>> GetPendingReportsAsync(CancellationToken ct = default);
    }

    public enum SarbReportType
    {
        CTR,
        STR,
        LARGE_VALUE_TRANSACTION,
        CROSS_BORDER,
        EXCHANGE_CONTROL,
        FIC_SECTION_28,
        FIC_SECTION_29
    }

    public class SarbReportingTriggerRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string TransactionType { get; set; } = string.Empty;
        public string SourceCountry { get; set; } = "ZA";
        public string DestinationCountry { get; set; } = string.Empty;
        public string BopCode { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public bool IsCashTransaction { get; set; }
        public bool IsCrossBorder { get; set; }
        public string AuthorizedDealerReference { get; set; } = string.Empty;
    }

    public class SarbReportingResult
    {
        public string ReportId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public bool ReportingRequired { get; set; }
        public List<SarbReportType> RequiredReports { get; set; } = new();
        public List<string> TriggerReasons { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; }
        public DateTime? FilingDeadline { get; set; }
        public string RegulatoryBody { get; set; } = "SARB";
        public string FicReference { get; set; } = string.Empty;
        public string AuditHash { get; set; } = string.Empty;
    }

    public class SarbCTRRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string TransactionType { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
    }

    public class SarbCTRResult
    {
        public string CTRId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string FicReference { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime FilingDeadline { get; set; }
        public string AuditHash { get; set; } = string.Empty;
    }

    public class SarbSTRRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SuspicionReason { get; set; } = string.Empty;
        public string ReportedBy { get; set; } = string.Empty;
        public List<string> SupportingEvidence { get; set; } = new();
        public string RiskLevel { get; set; } = "MEDIUM";
    }

    public class SarbSTRResult
    {
        public string STRId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string FicReference { get; set; } = string.Empty;
        public string FicSection { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime FilingDeadline { get; set; }
        public string AuditHash { get; set; } = string.Empty;
    }

    public class SarbLargeTransactionResult
    {
        public string DetectionId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public bool ThresholdExceeded { get; set; }
        public string ThresholdType { get; set; } = string.Empty;
        public decimal ThresholdAmount { get; set; }
        public bool ReportingTriggered { get; set; }
        public string ReportReference { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
    }

    public class SarbReportingTriggerService : ISarbReportingTriggerService
    {
        private readonly ILogger<SarbReportingTriggerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, SarbReportingResult> _pendingReports;

        private const decimal CashTransactionThresholdZAR = 24_999.99m;
        private const decimal LargeValueThresholdZAR = 25_000_000m;
        private const decimal CrossBorderReportingThresholdZAR = 10_000_000m;
        private const decimal SarbApprovalThresholdZAR = 25_000_000m;
        private const decimal InstitutionalReportingThresholdZAR = 100_000_000m;

        private static readonly Dictionary<string, decimal> CurrencyThresholds = new(StringComparer.OrdinalIgnoreCase)
        {
            ["ZAR"] = LargeValueThresholdZAR,
            ["USD"] = 1_000_000m,
            ["EUR"] = 900_000m,
            ["GBP"] = 800_000m
        };

        public SarbReportingTriggerService(
            ILogger<SarbReportingTriggerService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _pendingReports = new Dictionary<string, SarbReportingResult>();
        }

        public async Task<SarbReportingResult> EvaluateTransactionAsync(SarbReportingTriggerRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("SARB: Evaluating transaction {TransactionId} for reporting triggers. Amount: {Amount} {Currency}",
                request.TransactionId, request.Amount, request.Currency);

            var result = new SarbReportingResult
            {
                ReportId = $"SARB-RPT-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                TransactionId = request.TransactionId,
                EntityId = request.EntityId,
                Amount = request.Amount,
                Currency = request.Currency,
                EvaluatedAt = DateTime.UtcNow
            };

            var zarEquivalent = ConvertToZAR(request.Amount, request.Currency);

            if (request.IsCashTransaction && zarEquivalent > CashTransactionThresholdZAR)
            {
                result.RequiredReports.Add(SarbReportType.CTR);
                result.TriggerReasons.Add($"Cash transaction of {request.Amount:N2} {request.Currency} (ZAR {zarEquivalent:N2}) exceeds CTR threshold of ZAR {CashTransactionThresholdZAR:N2}");
                result.RequiredReports.Add(SarbReportType.FIC_SECTION_28);
            }

            if (zarEquivalent >= LargeValueThresholdZAR)
            {
                result.RequiredReports.Add(SarbReportType.LARGE_VALUE_TRANSACTION);
                result.TriggerReasons.Add($"Transaction of ZAR {zarEquivalent:N2} exceeds large value threshold of ZAR {LargeValueThresholdZAR:N2}");
            }

            if (zarEquivalent >= SarbApprovalThresholdZAR)
            {
                result.TriggerReasons.Add($"Transaction of ZAR {zarEquivalent:N2} requires prior SARB approval (threshold: ZAR {SarbApprovalThresholdZAR:N2})");
            }

            if (zarEquivalent >= InstitutionalReportingThresholdZAR)
            {
                result.TriggerReasons.Add($"Institutional-level transaction of ZAR {zarEquivalent:N2} triggers mandatory SARB reporting");
            }

            if (request.IsCrossBorder)
            {
                if (zarEquivalent >= CrossBorderReportingThresholdZAR)
                {
                    result.RequiredReports.Add(SarbReportType.CROSS_BORDER);
                    result.TriggerReasons.Add($"Cross-border transaction of ZAR {zarEquivalent:N2} exceeds reporting threshold");
                }

                if (string.IsNullOrWhiteSpace(request.BopCode))
                {
                    result.TriggerReasons.Add("Cross-border transaction missing Balance of Payments (BOP) code per SARB Exchange Control Regulations");
                    result.RequiredReports.Add(SarbReportType.EXCHANGE_CONTROL);
                }

                if (string.IsNullOrWhiteSpace(request.AuthorizedDealerReference))
                {
                    result.TriggerReasons.Add("Cross-border transaction missing Authorized Dealer reference");
                }
            }

            result.ReportingRequired = result.RequiredReports.Count > 0;

            if (result.ReportingRequired)
            {
                result.Status = "REPORTING_REQUIRED";
                result.FilingDeadline = result.RequiredReports.Contains(SarbReportType.FIC_SECTION_29)
                    ? DateTime.UtcNow.AddDays(1)
                    : DateTime.UtcNow.AddDays(15);
                result.FicReference = $"FIC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

                _pendingReports[result.ReportId] = result;

                _logger.LogWarning("SARB: Reporting triggered for transaction {TransactionId}. Reports required: {Reports}. Filing deadline: {Deadline}",
                    request.TransactionId, string.Join(", ", result.RequiredReports), result.FilingDeadline);
            }
            else
            {
                result.Status = "NO_REPORTING_REQUIRED";
            }

            var hashData = $"{result.ReportId}|{result.TransactionId}|{result.Amount}|{result.Currency}|{result.ReportingRequired}|{result.EvaluatedAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("SarbReportingEvaluation", new
            {
                result.ReportId,
                result.TransactionId,
                result.EntityId,
                result.ReportingRequired,
                requiredReports = result.RequiredReports.Select(r => r.ToString()).ToList(),
                triggerCount = result.TriggerReasons.Count,
                result.Status,
                result.AuditHash
            });

            return result;
        }

        public async Task<SarbCTRResult> GenerateCTRAsync(SarbCTRRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("SARB: Generating CTR for transaction {TransactionId}, Entity: {EntityId}",
                request.TransactionId, request.EntityId);

            var ctrResult = new SarbCTRResult
            {
                CTRId = $"CTR-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                TransactionId = request.TransactionId,
                Status = "GENERATED",
                FicReference = $"FIC-S28-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                GeneratedAt = DateTime.UtcNow,
                FilingDeadline = DateTime.UtcNow.AddDays(15)
            };

            var hashData = $"{ctrResult.CTRId}|{request.TransactionId}|{request.Amount}|{ctrResult.GeneratedAt:O}";
            using var sha256 = SHA256.Create();
            ctrResult.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("SarbCTRGenerated", new
            {
                ctrResult.CTRId,
                request.TransactionId,
                request.EntityId,
                request.Amount,
                request.Currency,
                ctrResult.FicReference,
                ctrResult.FilingDeadline,
                ctrResult.AuditHash
            });

            _logger.LogWarning("SARB: CTR {CTRId} generated for transaction {TransactionId}. FIC Reference: {FicRef}. Filing deadline: {Deadline}",
                ctrResult.CTRId, request.TransactionId, ctrResult.FicReference, ctrResult.FilingDeadline);

            return ctrResult;
        }

        public async Task<SarbSTRResult> GenerateSTRAsync(SarbSTRRequest request, CancellationToken ct = default)
        {
            _logger.LogWarning("SARB: Generating STR for entity {EntityId}, Transaction: {TransactionId}. Reason: {Reason}",
                request.EntityId, request.TransactionId, request.SuspicionReason);

            var ficSection = request.RiskLevel switch
            {
                "CRITICAL" => "Section 29 (Immediate)",
                "HIGH" => "Section 29",
                _ => "Section 28"
            };

            var strResult = new SarbSTRResult
            {
                STRId = $"STR-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                TransactionId = request.TransactionId,
                Status = "GENERATED",
                FicReference = $"FIC-S29-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                FicSection = ficSection,
                GeneratedAt = DateTime.UtcNow,
                FilingDeadline = request.RiskLevel == "CRITICAL" ? DateTime.UtcNow.AddDays(1) : DateTime.UtcNow.AddDays(15)
            };

            var hashData = $"{strResult.STRId}|{request.TransactionId}|{request.Amount}|{request.SuspicionReason}|{strResult.GeneratedAt:O}";
            using var sha256 = SHA256.Create();
            strResult.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("SarbSTRGenerated", new
            {
                strResult.STRId,
                request.TransactionId,
                request.EntityId,
                request.Amount,
                request.Currency,
                request.SuspicionReason,
                request.RiskLevel,
                strResult.FicSection,
                strResult.FicReference,
                strResult.FilingDeadline,
                evidenceCount = request.SupportingEvidence.Count,
                strResult.AuditHash
            });

            _logger.LogWarning("SARB: STR {STRId} generated. FIC {FicSection}, Reference: {FicRef}. Deadline: {Deadline}",
                strResult.STRId, ficSection, strResult.FicReference, strResult.FilingDeadline);

            return strResult;
        }

        public async Task<SarbLargeTransactionResult> DetectLargeValueTransactionAsync(decimal amount, string currency, string entityId, CancellationToken ct = default)
        {
            var zarEquivalent = ConvertToZAR(amount, currency);
            var threshold = CurrencyThresholds.GetValueOrDefault(currency.ToUpperInvariant(), LargeValueThresholdZAR);

            var result = new SarbLargeTransactionResult
            {
                DetectionId = $"LVT-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = entityId,
                Amount = amount,
                Currency = currency,
                ThresholdExceeded = amount >= threshold,
                ThresholdType = zarEquivalent >= InstitutionalReportingThresholdZAR ? "INSTITUTIONAL" : "STANDARD",
                ThresholdAmount = threshold,
                DetectedAt = DateTime.UtcNow
            };

            if (result.ThresholdExceeded)
            {
                result.ReportingTriggered = true;
                result.ReportReference = $"SARB-LVT-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

                _logger.LogWarning("SARB: Large value transaction detected. Entity: {EntityId}, Amount: {Amount} {Currency} (ZAR {ZarEquiv:N2}), Threshold: {Threshold:N2}",
                    entityId, amount, currency, zarEquivalent, threshold);

                await _auditTrail.LogAsync("SarbLargeValueDetected", new
                {
                    result.DetectionId,
                    entityId,
                    amount,
                    currency,
                    zarEquivalent,
                    result.ThresholdType,
                    threshold,
                    result.ReportReference
                });
            }

            return result;
        }

        public async Task<List<SarbReportingResult>> GetPendingReportsAsync(CancellationToken ct = default)
        {
            var pending = _pendingReports.Values
                .Where(r => r.Status == "REPORTING_REQUIRED")
                .OrderBy(r => r.FilingDeadline)
                .ToList();

            await _auditTrail.LogAsync("SarbPendingReportsQuery", new { count = pending.Count });

            return pending;
        }

        private static decimal ConvertToZAR(decimal amount, string currency)
        {
            return currency.ToUpperInvariant() switch
            {
                "ZAR" => amount,
                "USD" => amount * 18.5m,
                "EUR" => amount * 20.0m,
                "GBP" => amount * 23.5m,
                "CHF" => amount * 21.0m,
                "JPY" => amount * 0.12m,
                "AUD" => amount * 12.0m,
                "CAD" => amount * 13.5m,
                _ => amount * 18.5m
            };
        }
    }
}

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
    public interface IEnhancedDueDiligenceService
    {
        Task<EDDAssessmentResult> AssessTransactionAsync(EDDAssessmentRequest request, CancellationToken ct = default);
        Task<EDDAssessmentResult> EscalateToEDDAsync(string entityId, string reason, EDDTriggerSource triggerSource, CancellationToken ct = default);
        Task<EDDStatusResult> GetEDDStatusAsync(string entityId, CancellationToken ct = default);
        Task<EDDAssessmentResult> PerformPeriodicReviewAsync(string entityId, CancellationToken ct = default);
    }

    public enum EDDLevel
    {
        NONE = 0,
        STANDARD = 1,
        ENHANCED = 2,
        CRITICAL = 3
    }

    public enum EDDTriggerSource
    {
        HIGH_VALUE_TRANSACTION,
        HIGH_RISK_JURISDICTION,
        PEP_MATCH,
        ADVERSE_MEDIA,
        SANCTIONS_NEAR_MATCH,
        UNUSUAL_ACTIVITY,
        AEDD_ESCALATION,
        MANUAL_REVIEW,
        REGULATORY_REQUEST,
        PERIODIC_REVIEW
    }

    public class EDDAssessmentRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string CounterpartyName { get; set; } = string.Empty;
        public string CounterpartyCountry { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string SourceOfFunds { get; set; } = string.Empty;
        public string PurposeOfTransaction { get; set; } = string.Empty;
        public bool IsCrossBorder { get; set; }
        public bool IsPEP { get; set; }
        public Dictionary<string, string> AdditionalData { get; set; } = new();
    }

    public class EDDAssessmentResult
    {
        public string AssessmentId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public bool EDDRequired { get; set; }
        public EDDLevel Level { get; set; } = EDDLevel.NONE;
        public string Status { get; set; } = string.Empty;
        public List<string> TriggerReasons { get; set; } = new();
        public List<string> RequiredActions { get; set; } = new();
        public List<EDDTriggerSource> TriggerSources { get; set; } = new();
        public double RiskScore { get; set; }
        public string Recommendation { get; set; } = string.Empty;
        public DateTime AssessedAt { get; set; }
        public DateTime? NextReviewDate { get; set; }
        public string ApprovalReference { get; set; } = string.Empty;
        public bool RequiresManualReview { get; set; }
        public string AuditHash { get; set; } = string.Empty;
    }

    public class EDDStatusResult
    {
        public string EntityId { get; set; } = string.Empty;
        public bool IsUnderEDD { get; set; }
        public EDDLevel CurrentLevel { get; set; } = EDDLevel.NONE;
        public DateTime? EDDStartDate { get; set; }
        public DateTime? LastReviewDate { get; set; }
        public DateTime? NextReviewDate { get; set; }
        public List<string> ActiveTriggers { get; set; } = new();
        public int TotalAssessments { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class EnhancedDueDiligenceService : IEnhancedDueDiligenceService
    {
        private readonly ILogger<EnhancedDueDiligenceService> _logger;
        private readonly IAuditTrail _auditTrail;

        private static readonly HashSet<string> HighRiskJurisdictions = new(StringComparer.OrdinalIgnoreCase)
        {
            "IR", "KP", "SY", "CU", "VE", "MM", "YE", "SO", "LY", "SD",
            "AF", "IQ", "LB", "ML", "SS", "CF", "CD", "ER", "GW", "HT"
        };

        private const decimal HighValueThresholdUSD = 1_000_000m;
        private const decimal HighValueThresholdZAR = 25_000_000m;
        private const decimal HighValueThresholdEUR = 900_000m;
        private const decimal HighValueThresholdGBP = 800_000m;
        private const decimal CriticalThresholdUSD = 10_000_000m;

        public EnhancedDueDiligenceService(
            ILogger<EnhancedDueDiligenceService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<EDDAssessmentResult> AssessTransactionAsync(EDDAssessmentRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("EDD: Assessing transaction {TransactionId} for entity {EntityId}, Amount: {Amount} {Currency}",
                request.TransactionId, request.EntityId, request.Amount, request.Currency);

            var result = new EDDAssessmentResult
            {
                AssessmentId = $"EDD-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = request.EntityId,
                AssessedAt = DateTime.UtcNow
            };

            var triggers = new List<EDDTriggerSource>();
            var reasons = new List<string>();
            double riskScore = 0.0;

            if (IsHighValueTransaction(request.Amount, request.Currency))
            {
                triggers.Add(EDDTriggerSource.HIGH_VALUE_TRANSACTION);
                reasons.Add($"High-value transaction: {request.Amount:N2} {request.Currency} exceeds EDD threshold");
                riskScore += 0.3;
            }

            if (IsCriticalValueTransaction(request.Amount, request.Currency))
            {
                reasons.Add($"Critical-value transaction: {request.Amount:N2} {request.Currency} exceeds critical threshold");
                riskScore += 0.3;
            }

            if (!string.IsNullOrWhiteSpace(request.CounterpartyCountry) &&
                HighRiskJurisdictions.Contains(request.CounterpartyCountry))
            {
                triggers.Add(EDDTriggerSource.HIGH_RISK_JURISDICTION);
                reasons.Add($"Counterparty in high-risk jurisdiction: {request.CounterpartyCountry}");
                riskScore += 0.25;
            }

            if (request.IsPEP)
            {
                triggers.Add(EDDTriggerSource.PEP_MATCH);
                reasons.Add("Entity identified as Politically Exposed Person (PEP)");
                riskScore += 0.2;
            }

            if (request.IsCrossBorder && request.Amount > 500_000m)
            {
                reasons.Add("Large cross-border transaction requires enhanced scrutiny");
                riskScore += 0.1;
            }

            if (string.IsNullOrWhiteSpace(request.SourceOfFunds))
            {
                reasons.Add("Source of funds not declared");
                riskScore += 0.15;
            }

            if (string.IsNullOrWhiteSpace(request.PurposeOfTransaction))
            {
                reasons.Add("Purpose of transaction not declared");
                riskScore += 0.1;
            }

            riskScore = Math.Min(1.0, riskScore);

            result.EDDRequired = triggers.Count > 0 || riskScore >= 0.3;
            result.TriggerSources = triggers;
            result.TriggerReasons = reasons;
            result.RiskScore = riskScore;

            if (riskScore >= 0.7)
            {
                result.Level = EDDLevel.CRITICAL;
                result.RequiresManualReview = true;
                result.RequiredActions.Add("Immediate senior compliance officer review required");
                result.RequiredActions.Add("Obtain independent source of funds verification");
                result.RequiredActions.Add("Enhanced counterparty due diligence required");
                result.Recommendation = "HOLD_AND_REVIEW";
                result.NextReviewDate = DateTime.UtcNow.AddDays(7);
            }
            else if (riskScore >= 0.4)
            {
                result.Level = EDDLevel.ENHANCED;
                result.RequiresManualReview = true;
                result.RequiredActions.Add("Compliance officer review required");
                result.RequiredActions.Add("Verify source of funds documentation");
                result.Recommendation = "REVIEW_BEFORE_PROCESSING";
                result.NextReviewDate = DateTime.UtcNow.AddDays(30);
            }
            else if (result.EDDRequired)
            {
                result.Level = EDDLevel.STANDARD;
                result.RequiredActions.Add("Standard enhanced monitoring applied");
                result.Recommendation = "PROCESS_WITH_MONITORING";
                result.NextReviewDate = DateTime.UtcNow.AddDays(90);
            }
            else
            {
                result.Level = EDDLevel.NONE;
                result.Recommendation = "PROCESS_NORMALLY";
            }

            result.Status = result.EDDRequired ? "EDD_TRIGGERED" : "STANDARD_DUE_DILIGENCE";
            result.ApprovalReference = result.EDDRequired
                ? $"EDD-REF-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}"
                : string.Empty;

            var hashData = $"{result.AssessmentId}|{result.EntityId}|{result.Level}|{result.RiskScore}|{result.AssessedAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("EDDAssessmentCompleted", new
            {
                result.AssessmentId,
                result.EntityId,
                result.EDDRequired,
                level = result.Level.ToString(),
                result.RiskScore,
                triggerCount = triggers.Count,
                result.Status,
                result.AuditHash
            });

            _logger.LogInformation("EDD: Assessment {AssessmentId} completed for {EntityId}. EDD Required: {EDDRequired}, Level: {Level}, Risk Score: {RiskScore:F2}",
                result.AssessmentId, result.EntityId, result.EDDRequired, result.Level, result.RiskScore);

            return result;
        }

        public async Task<EDDAssessmentResult> EscalateToEDDAsync(string entityId, string reason, EDDTriggerSource triggerSource, CancellationToken ct = default)
        {
            _logger.LogWarning("EDD: Escalation triggered for entity {EntityId}. Source: {TriggerSource}, Reason: {Reason}",
                entityId, triggerSource, reason);

            var result = new EDDAssessmentResult
            {
                AssessmentId = $"EDD-ESC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = entityId,
                EDDRequired = true,
                Level = triggerSource == EDDTriggerSource.AEDD_ESCALATION ? EDDLevel.CRITICAL : EDDLevel.ENHANCED,
                Status = "EDD_ESCALATED",
                TriggerSources = new List<EDDTriggerSource> { triggerSource },
                TriggerReasons = new List<string> { reason },
                RiskScore = triggerSource == EDDTriggerSource.AEDD_ESCALATION ? 0.85 : 0.6,
                RequiresManualReview = true,
                Recommendation = "HOLD_AND_REVIEW",
                AssessedAt = DateTime.UtcNow,
                NextReviewDate = DateTime.UtcNow.AddDays(7),
                ApprovalReference = $"EDD-ESC-REF-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}"
            };

            result.RequiredActions.Add("Senior compliance officer review required due to escalation");
            result.RequiredActions.Add($"Escalation source: {triggerSource}");

            var hashData = $"{result.AssessmentId}|{result.EntityId}|{result.Level}|{result.RiskScore}|{result.AssessedAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("EDDEscalation", new
            {
                result.AssessmentId,
                result.EntityId,
                triggerSource = triggerSource.ToString(),
                reason,
                level = result.Level.ToString(),
                result.RiskScore,
                result.AuditHash
            });

            return result;
        }

        public async Task<EDDStatusResult> GetEDDStatusAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("EDD: Retrieving EDD status for entity {EntityId}", entityId);

            await _auditTrail.LogAsync("EDDStatusQuery", new { entityId, timestamp = DateTime.UtcNow });

            return new EDDStatusResult
            {
                EntityId = entityId,
                IsUnderEDD = false,
                CurrentLevel = EDDLevel.NONE,
                Status = "NO_ACTIVE_EDD"
            };
        }

        public async Task<EDDAssessmentResult> PerformPeriodicReviewAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("EDD: Performing periodic review for entity {EntityId}", entityId);

            var request = new EDDAssessmentRequest
            {
                EntityId = entityId,
                TransactionId = $"PERIODIC-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            var result = await AssessTransactionAsync(request, ct);
            result.Status = "PERIODIC_REVIEW_COMPLETED";

            await _auditTrail.LogAsync("EDDPeriodicReview", new
            {
                result.AssessmentId,
                entityId,
                result.EDDRequired,
                level = result.Level.ToString(),
                result.RiskScore
            });

            return result;
        }

        private bool IsHighValueTransaction(decimal amount, string currency)
        {
            return currency.ToUpperInvariant() switch
            {
                "USD" => amount >= HighValueThresholdUSD,
                "ZAR" => amount >= HighValueThresholdZAR,
                "EUR" => amount >= HighValueThresholdEUR,
                "GBP" => amount >= HighValueThresholdGBP,
                _ => amount >= HighValueThresholdUSD
            };
        }

        private bool IsCriticalValueTransaction(decimal amount, string currency)
        {
            var usdEquivalent = currency.ToUpperInvariant() switch
            {
                "USD" => amount,
                "ZAR" => amount / 18.5m,
                "EUR" => amount * 1.08m,
                "GBP" => amount * 1.27m,
                _ => amount
            };
            return usdEquivalent >= CriticalThresholdUSD;
        }
    }
}

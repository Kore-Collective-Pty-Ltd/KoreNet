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
    public interface IAdverseEventDueDiligenceService
    {
        Task<AEDDAssessmentResult> EvaluateAdverseEventAsync(AEDDRequest request, CancellationToken ct = default);
        Task<AEDDAssessmentResult> FlagEntityAsync(string entityId, AdverseEventType eventType, string description, CancellationToken ct = default);
        Task<AEDDStatusResult> GetAEDDStatusAsync(string entityId, CancellationToken ct = default);
        Task<List<AEDDAssessmentResult>> GetActiveAEDDFlagsAsync(CancellationToken ct = default);
        Task<AEDDAssessmentResult> ResolveAEDDFlagAsync(string flagId, string resolvedBy, string resolution, CancellationToken ct = default);
    }

    public enum AdverseEventType
    {
        SANCTIONS_PROXIMITY,
        FRAUD_ASSOCIATION,
        REGULATORY_ACTION,
        ADVERSE_MEDIA,
        LITIGATION,
        BANKRUPTCY,
        TERRORISM_FINANCING,
        TAX_EVASION,
        MONEY_LAUNDERING,
        CORRUPTION,
        ENVIRONMENTAL_CRIME,
        HUMAN_TRAFFICKING
    }

    public enum AEDDSeverity
    {
        LOW = 1,
        MEDIUM = 2,
        HIGH = 3,
        CRITICAL = 4
    }

    public class AEDDRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public AdverseEventType EventType { get; set; }
        public string EventDescription { get; set; } = string.Empty;
        public string SourceReference { get; set; } = string.Empty;
        public DateTime EventDate { get; set; } = DateTime.UtcNow;
        public string CountryCode { get; set; } = string.Empty;
        public Dictionary<string, string> Evidence { get; set; } = new();
    }

    public class AEDDAssessmentResult
    {
        public string FlagId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public bool AEDDFlagged { get; set; }
        public AdverseEventType EventType { get; set; }
        public AEDDSeverity Severity { get; set; }
        public string Status { get; set; } = string.Empty;
        public string EventDescription { get; set; } = string.Empty;
        public List<string> RequiredActions { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public bool EDDEscalationTriggered { get; set; }
        public string EDDEscalationReference { get; set; } = string.Empty;
        public bool TransactionBlockApplied { get; set; }
        public double RiskScore { get; set; }
        public DateTime FlaggedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolvedBy { get; set; }
        public string? Resolution { get; set; }
        public string AuditHash { get; set; } = string.Empty;
    }

    public class AEDDStatusResult
    {
        public string EntityId { get; set; } = string.Empty;
        public bool HasActiveFlags { get; set; }
        public int ActiveFlagCount { get; set; }
        public AEDDSeverity HighestSeverity { get; set; }
        public List<AEDDAssessmentResult> ActiveFlags { get; set; } = new();
        public string OverallStatus { get; set; } = string.Empty;
    }

    public class AdverseEventDueDiligenceService : IAdverseEventDueDiligenceService
    {
        private readonly ILogger<AdverseEventDueDiligenceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEnhancedDueDiligenceService _eddService;
        private readonly Dictionary<string, AEDDAssessmentResult> _activeFlags;

        private static readonly Dictionary<AdverseEventType, AEDDSeverity> DefaultSeverityMap = new()
        {
            [AdverseEventType.SANCTIONS_PROXIMITY] = AEDDSeverity.CRITICAL,
            [AdverseEventType.FRAUD_ASSOCIATION] = AEDDSeverity.CRITICAL,
            [AdverseEventType.TERRORISM_FINANCING] = AEDDSeverity.CRITICAL,
            [AdverseEventType.MONEY_LAUNDERING] = AEDDSeverity.CRITICAL,
            [AdverseEventType.HUMAN_TRAFFICKING] = AEDDSeverity.CRITICAL,
            [AdverseEventType.REGULATORY_ACTION] = AEDDSeverity.HIGH,
            [AdverseEventType.CORRUPTION] = AEDDSeverity.HIGH,
            [AdverseEventType.TAX_EVASION] = AEDDSeverity.HIGH,
            [AdverseEventType.ADVERSE_MEDIA] = AEDDSeverity.MEDIUM,
            [AdverseEventType.LITIGATION] = AEDDSeverity.MEDIUM,
            [AdverseEventType.ENVIRONMENTAL_CRIME] = AEDDSeverity.MEDIUM,
            [AdverseEventType.BANKRUPTCY] = AEDDSeverity.LOW
        };

        public AdverseEventDueDiligenceService(
            ILogger<AdverseEventDueDiligenceService> logger,
            IAuditTrail auditTrail,
            IEnhancedDueDiligenceService eddService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _eddService = eddService;
            _activeFlags = new Dictionary<string, AEDDAssessmentResult>();
        }

        public async Task<AEDDAssessmentResult> EvaluateAdverseEventAsync(AEDDRequest request, CancellationToken ct = default)
        {
            _logger.LogWarning("AEDD: Evaluating adverse event for entity {EntityId}. Type: {EventType}",
                request.EntityId, request.EventType);

            var severity = DefaultSeverityMap.GetValueOrDefault(request.EventType, AEDDSeverity.MEDIUM);

            var result = new AEDDAssessmentResult
            {
                FlagId = $"AEDD-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = request.EntityId,
                AEDDFlagged = true,
                EventType = request.EventType,
                Severity = severity,
                EventDescription = request.EventDescription,
                RiskScore = CalculateRiskScore(request.EventType, severity),
                FlaggedAt = DateTime.UtcNow,
                Status = "ACTIVE"
            };

            PopulateRequiredActions(result);

            if (severity >= AEDDSeverity.HIGH)
            {
                result.TransactionBlockApplied = severity == AEDDSeverity.CRITICAL;

                var eddResult = await _eddService.EscalateToEDDAsync(
                    request.EntityId,
                    $"AEDD escalation: {request.EventType} - {request.EventDescription}",
                    EDDTriggerSource.AEDD_ESCALATION,
                    ct);

                result.EDDEscalationTriggered = true;
                result.EDDEscalationReference = eddResult.AssessmentId;

                _logger.LogWarning("AEDD: EDD escalation triggered for entity {EntityId}. EDD Reference: {EDDReference}",
                    request.EntityId, eddResult.AssessmentId);
            }

            var hashData = $"{result.FlagId}|{result.EntityId}|{result.EventType}|{result.Severity}|{result.FlaggedAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            _activeFlags[result.FlagId] = result;

            await _auditTrail.LogAsync("AEDDFlagCreated", new
            {
                result.FlagId,
                result.EntityId,
                eventType = result.EventType.ToString(),
                severity = result.Severity.ToString(),
                result.RiskScore,
                result.EDDEscalationTriggered,
                result.TransactionBlockApplied,
                result.AuditHash
            });

            return result;
        }

        public async Task<AEDDAssessmentResult> FlagEntityAsync(string entityId, AdverseEventType eventType, string description, CancellationToken ct = default)
        {
            var request = new AEDDRequest
            {
                EntityId = entityId,
                EventType = eventType,
                EventDescription = description,
                EventDate = DateTime.UtcNow
            };

            return await EvaluateAdverseEventAsync(request, ct);
        }

        public async Task<AEDDStatusResult> GetAEDDStatusAsync(string entityId, CancellationToken ct = default)
        {
            _logger.LogInformation("AEDD: Retrieving status for entity {EntityId}", entityId);

            var entityFlags = _activeFlags.Values
                .Where(f => f.EntityId == entityId && f.Status == "ACTIVE")
                .OrderByDescending(f => f.Severity)
                .ToList();

            var statusResult = new AEDDStatusResult
            {
                EntityId = entityId,
                HasActiveFlags = entityFlags.Count > 0,
                ActiveFlagCount = entityFlags.Count,
                HighestSeverity = entityFlags.Count > 0 ? entityFlags.Max(f => f.Severity) : AEDDSeverity.LOW,
                ActiveFlags = entityFlags,
                OverallStatus = entityFlags.Count > 0 ? "FLAGGED" : "CLEAR"
            };

            await _auditTrail.LogAsync("AEDDStatusQuery", new
            {
                entityId,
                statusResult.HasActiveFlags,
                statusResult.ActiveFlagCount,
                highestSeverity = statusResult.HighestSeverity.ToString()
            });

            return statusResult;
        }

        public async Task<List<AEDDAssessmentResult>> GetActiveAEDDFlagsAsync(CancellationToken ct = default)
        {
            var activeFlags = _activeFlags.Values
                .Where(f => f.Status == "ACTIVE")
                .OrderByDescending(f => f.Severity)
                .ThenByDescending(f => f.FlaggedAt)
                .ToList();

            await _auditTrail.LogAsync("AEDDActiveFlagsQuery", new { count = activeFlags.Count });

            return activeFlags;
        }

        public async Task<AEDDAssessmentResult> ResolveAEDDFlagAsync(string flagId, string resolvedBy, string resolution, CancellationToken ct = default)
        {
            if (!_activeFlags.TryGetValue(flagId, out var flag))
            {
                return new AEDDAssessmentResult
                {
                    FlagId = flagId,
                    Status = "NOT_FOUND",
                    AEDDFlagged = false
                };
            }

            flag.Status = "RESOLVED";
            flag.ResolvedAt = DateTime.UtcNow;
            flag.ResolvedBy = resolvedBy;
            flag.Resolution = resolution;

            _logger.LogInformation("AEDD: Flag {FlagId} resolved by {ResolvedBy}. Resolution: {Resolution}",
                flagId, resolvedBy, resolution);

            await _auditTrail.LogAsync("AEDDFlagResolved", new
            {
                flagId,
                flag.EntityId,
                resolvedBy,
                resolution,
                resolvedAt = flag.ResolvedAt
            });

            return flag;
        }

        private static double CalculateRiskScore(AdverseEventType eventType, AEDDSeverity severity)
        {
            var baseScore = severity switch
            {
                AEDDSeverity.CRITICAL => 0.85,
                AEDDSeverity.HIGH => 0.65,
                AEDDSeverity.MEDIUM => 0.45,
                AEDDSeverity.LOW => 0.25,
                _ => 0.3
            };

            var typeModifier = eventType switch
            {
                AdverseEventType.SANCTIONS_PROXIMITY => 0.15,
                AdverseEventType.TERRORISM_FINANCING => 0.15,
                AdverseEventType.FRAUD_ASSOCIATION => 0.10,
                AdverseEventType.MONEY_LAUNDERING => 0.10,
                _ => 0.0
            };

            return Math.Min(1.0, baseScore + typeModifier);
        }

        private static void PopulateRequiredActions(AEDDAssessmentResult result)
        {
            switch (result.Severity)
            {
                case AEDDSeverity.CRITICAL:
                    result.RequiredActions.Add("IMMEDIATE: Block all pending transactions for entity");
                    result.RequiredActions.Add("IMMEDIATE: Notify senior compliance officer");
                    result.RequiredActions.Add("File Suspicious Transaction Report (STR) with FIC");
                    result.RequiredActions.Add("Preserve all transaction records for entity");
                    result.RequiredActions.Add("Conduct full relationship review");
                    result.Recommendations.Add("Consider filing SARB report if cross-border transactions involved");
                    result.Recommendations.Add("Engage external forensic compliance review");
                    break;

                case AEDDSeverity.HIGH:
                    result.RequiredActions.Add("Escalate to compliance officer within 24 hours");
                    result.RequiredActions.Add("Apply enhanced monitoring to all entity transactions");
                    result.RequiredActions.Add("Request updated KYC documentation");
                    result.RequiredActions.Add("Review all transactions in last 90 days");
                    result.Recommendations.Add("Consider filing STR with FIC if suspicious patterns identified");
                    break;

                case AEDDSeverity.MEDIUM:
                    result.RequiredActions.Add("Flag for next scheduled compliance review");
                    result.RequiredActions.Add("Apply enhanced monitoring for 30 days");
                    result.RequiredActions.Add("Document adverse event details");
                    result.Recommendations.Add("Monitor for pattern changes");
                    break;

                case AEDDSeverity.LOW:
                    result.RequiredActions.Add("Log adverse event for record");
                    result.RequiredActions.Add("Include in next periodic review");
                    result.Recommendations.Add("Continue standard monitoring");
                    break;
            }
        }
    }
}

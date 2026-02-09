using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;
using System.Security.Cryptography;

namespace MLG.AnomalyHunt.Module.Services
{
    /// <summary>
    /// Sentinel event publisher for MLG Banking Anomaly cases
    /// Emits KorePulse and Omnivision events for detected anomalies
    /// </summary>
    public interface ISentinelEventPublisher
    {
        Task PublishPaymentAnomalyDetectedAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
        Task PublishEvidencePackCreatedAsync(MLGCaseEntity caseEntity, EvidencePack pack, CancellationToken ct = default);
        Task PublishCaseStatusChangedAsync(MLGCaseEntity caseEntity, string previousStatus, CancellationToken ct = default);
        Task<OpsTicketPayload?> CreateOpsTicketPayloadAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
    }

    public class SentinelEventPublisher : ISentinelEventPublisher
    {
        private readonly ILogger<SentinelEventPublisher> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly IKorePulseClient? _korePulseClient;
        private readonly IOmnivisionClient? _omnivisionClient;

        public SentinelEventPublisher(
            ILogger<SentinelEventPublisher> logger,
            MLGAnomalyHuntConfig config,
            IKorePulseClient? korePulseClient = null,
            IOmnivisionClient? omnivisionClient = null)
        {
            _logger = logger;
            _config = config;
            _korePulseClient = korePulseClient;
            _omnivisionClient = omnivisionClient;
        }

        public async Task PublishPaymentAnomalyDetectedAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            var evt = new PaymentAnomalyDetectedEvent
            {
                EventId = $"PAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                EventType = "PaymentAnomalyDetected",
                Timestamp = DateTime.UtcNow,
                CaseId = caseEntity.CaseId,
                BankCode = caseEntity.BankCode,
                BankName = caseEntity.BankName,
                ScenarioType = caseEntity.ScenarioType,
                Severity = caseEntity.Severity,
                Amount = caseEntity.Amount,
                Currency = caseEntity.Currency,
                UETR = caseEntity.UETR,
                ACHTraceNumber = caseEntity.ACHTraceNumber,
                MT103Reference = caseEntity.MT103Reference,
                DetectedAt = caseEntity.DetectedAt,
                ExplanationSummary = caseEntity.ExplanationSummary
            };

            _logger.LogInformation("Publishing PaymentAnomalyDetected event for case {CaseId}, severity {Severity}",
                caseEntity.CaseId, caseEntity.Severity);

            if (_korePulseClient != null)
            {
                try
                {
                    await _korePulseClient.PublishEventAsync("PaymentAnomalyDetected", evt, ct);
                    _logger.LogInformation("KorePulse event published for case {CaseId}", caseEntity.CaseId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to publish KorePulse event for case {CaseId}", caseEntity.CaseId);
                }
            }
            else
            {
                _logger.LogWarning("KorePulse client not available, event logged locally: {EventJson}",
                    JsonSerializer.Serialize(evt));
            }

            if (_omnivisionClient != null)
            {
                try
                {
                    await _omnivisionClient.RecordEventAsync("PaymentAnomalyDetected", evt, ct);
                    _logger.LogInformation("Omnivision event recorded for case {CaseId}", caseEntity.CaseId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to record Omnivision event for case {CaseId}", caseEntity.CaseId);
                }
            }
            else
            {
                _logger.LogWarning("Omnivision client not available, event logged locally");
            }
        }

        public async Task PublishEvidencePackCreatedAsync(MLGCaseEntity caseEntity, EvidencePack pack, CancellationToken ct = default)
        {
            var evt = new EvidencePackCreatedEvent
            {
                EventId = $"EPC-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                EventType = "EvidencePackCreated",
                Timestamp = DateTime.UtcNow,
                CaseId = caseEntity.CaseId,
                PackId = pack.PackId,
                ArtifactCount = pack.Artifacts.Count,
                ManifestHash = pack.Manifest.ManifestHash,
                LICKSignatureCount = pack.LICKSignatures.Count,
                UVVerificationCount = pack.UVVerifications.Count,
                OmnivisionTraceId = pack.OmnivisionTrace?.TraceId,
                CaseFolderPath = caseEntity.CaseFolderPath
            };

            _logger.LogInformation("Publishing EvidencePackCreated event for case {CaseId}, pack {PackId}",
                caseEntity.CaseId, pack.PackId);

            if (_korePulseClient != null)
            {
                try
                {
                    await _korePulseClient.PublishEventAsync("EvidencePackCreated", evt, ct);
                    _logger.LogInformation("KorePulse event published for evidence pack {PackId}", pack.PackId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to publish KorePulse event for evidence pack {PackId}", pack.PackId);
                }
            }
            else
            {
                _logger.LogWarning("KorePulse client not available, event logged locally: {EventJson}",
                    JsonSerializer.Serialize(evt));
            }

            if (_omnivisionClient != null)
            {
                try
                {
                    await _omnivisionClient.RecordEventAsync("EvidencePackCreated", evt, ct);
                    _logger.LogInformation("Omnivision event recorded for evidence pack {PackId}", pack.PackId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to record Omnivision event for evidence pack {PackId}", pack.PackId);
                }
            }
            else
            {
                _logger.LogWarning("Omnivision client not available, event logged locally");
            }
        }

        public async Task PublishCaseStatusChangedAsync(MLGCaseEntity caseEntity, string previousStatus, CancellationToken ct = default)
        {
            var evt = new
            {
                EventId = $"CSC-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                EventType = "CaseStatusChanged",
                Timestamp = DateTime.UtcNow,
                CaseId = caseEntity.CaseId,
                PreviousStatus = previousStatus,
                NewStatus = caseEntity.Status,
                Severity = caseEntity.Severity,
                UpdatedAt = caseEntity.UpdatedAt
            };

            _logger.LogInformation("Publishing CaseStatusChanged event for case {CaseId}: {Previous} -> {New}",
                caseEntity.CaseId, previousStatus, caseEntity.Status);

            if (_korePulseClient != null)
            {
                try
                {
                    await _korePulseClient.PublishEventAsync("CaseStatusChanged", evt, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to publish CaseStatusChanged event for case {CaseId}", caseEntity.CaseId);
                }
            }
            else
            {
                _logger.LogWarning("KorePulse client not available, event logged locally: {EventJson}",
                    JsonSerializer.Serialize(evt));
            }
        }

        public async Task<OpsTicketPayload?> CreateOpsTicketPayloadAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            if (!_config.Security.Omnivision.EnableOpsTickets)
            {
                _logger.LogInformation("Ops ticket creation disabled, skipping for case {CaseId}", caseEntity.CaseId);
                return null;
            }

            var payload = new OpsTicketPayload
            {
                TicketId = $"OPS-MLG-{caseEntity.CaseId}",
                Title = $"[MLG Anomaly] {caseEntity.ScenarioType} - {caseEntity.BankName} - Severity {caseEntity.Severity}",
                Description = BuildOpsTicketDescription(caseEntity),
                Priority = MapSeverityToPriority(caseEntity.Severity),
                Category = "BANKING_ANOMALY",
                SubCategory = caseEntity.ScenarioType,
                AssignedTeam = "MLG_COMPLIANCE",
                Tags = new List<string>
                {
                    "MLG",
                    "ANOMALY",
                    caseEntity.ScenarioType,
                    caseEntity.BankCode,
                    $"SEVERITY_{caseEntity.Severity}"
                },
                Metadata = new Dictionary<string, object>
                {
                    ["caseId"] = caseEntity.CaseId,
                    ["bankCode"] = caseEntity.BankCode,
                    ["amount"] = caseEntity.Amount,
                    ["currency"] = caseEntity.Currency,
                    ["uetr"] = caseEntity.UETR ?? "",
                    ["detectedAt"] = caseEntity.DetectedAt.ToString("O"),
                    ["caseFolderPath"] = caseEntity.CaseFolderPath ?? ""
                },
                CreatedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Created ops ticket payload for case {CaseId}: {TicketId}",
                caseEntity.CaseId, payload.TicketId);

            return payload;
        }

        private string BuildOpsTicketDescription(MLGCaseEntity caseEntity)
        {
            var sb = new StringBuilder();

            sb.AppendLine("## MLG Banking Anomaly Detected");
            sb.AppendLine();
            sb.AppendLine($"**Case ID:** {caseEntity.CaseId}");
            sb.AppendLine($"**Scenario:** {caseEntity.ScenarioType}");
            sb.AppendLine($"**Severity:** Level {caseEntity.Severity}");
            sb.AppendLine($"**Bank:** {caseEntity.BankName} ({caseEntity.BankCode})");
            sb.AppendLine($"**Amount:** {caseEntity.Amount:N2} {caseEntity.Currency}");
            sb.AppendLine($"**Detected:** {caseEntity.DetectedAt:u}");
            sb.AppendLine();

            if (!string.IsNullOrEmpty(caseEntity.UETR))
                sb.AppendLine($"**UETR:** {caseEntity.UETR}");
            if (!string.IsNullOrEmpty(caseEntity.ACHTraceNumber))
                sb.AppendLine($"**ACH Trace:** {caseEntity.ACHTraceNumber}");
            if (!string.IsNullOrEmpty(caseEntity.MT103Reference))
                sb.AppendLine($"**MT103 Ref:** {caseEntity.MT103Reference}");

            sb.AppendLine();
            sb.AppendLine("### Summary");
            sb.AppendLine(caseEntity.ExplanationSummary);

            sb.AppendLine();
            sb.AppendLine("### Required Actions");

            if (caseEntity.ScenarioType == "IOLTA_LIMBO")
            {
                sb.AppendLine("1. Review custody evidence and timeline");
                sb.AppendLine("2. Contact bank for hold reason and release timeline");
                sb.AppendLine("3. Verify notification audit trail");
                sb.AppendLine("4. Escalate if funds not released within SLA");
            }
            else
            {
                sb.AppendLine("1. Review credit and rejection evidence");
                sb.AppendLine("2. Contact bank for notification audit trail");
                sb.AppendLine("3. Request explanation for missing notifications");
                sb.AppendLine("4. Document for potential regulatory filing");
            }

            sb.AppendLine();
            sb.AppendLine($"**Evidence Pack:** {caseEntity.CaseFolderPath}");

            return sb.ToString();
        }

        private string MapSeverityToPriority(int severity)
        {
            return severity switch
            {
                5 => "CRITICAL",
                4 => "HIGH",
                3 => "MEDIUM",
                2 => "LOW",
                _ => "INFO"
            };
        }
    }

    public class OpsTicketPayload
    {
        public string TicketId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string SubCategory { get; set; } = string.Empty;
        public string AssignedTeam { get; set; } = string.Empty;
        public List<string> Tags { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
        public DateTime CreatedAt { get; set; }
    }

    public interface IKorePulseClient
    {
        Task PublishEventAsync<T>(string eventType, T eventData, CancellationToken ct = default);
    }

    public interface IOmnivisionClient
    {
        Task RecordEventAsync<T>(string eventType, T eventData, CancellationToken ct = default);
    }

    public class KorePulseClient : IKorePulseClient
    {
        private readonly ILogger<KorePulseClient> _logger;
        private readonly HttpClient _httpClient;
        private readonly string _baseUrl;

        public KorePulseClient(ILogger<KorePulseClient> logger, HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
            _baseUrl = Environment.GetEnvironmentVariable("KOREPULSE_URL") ?? "http://korepulse:8080";
        }

        public async Task PublishEventAsync<T>(string eventType, T eventData, CancellationToken ct = default)
        {
            var payload = new
            {
                eventType,
                eventData,
                timestamp = DateTime.UtcNow,
                source = "MLG.AnomalyHunt"
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync($"{_baseUrl}/api/events", content, ct);
                response.EnsureSuccessStatusCode();
                _logger.LogInformation("KorePulse event published: {EventType}", eventType);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to publish KorePulse event: {EventType}", eventType);
                throw;
            }
        }
    }

    public class OmnivisionClient : IOmnivisionClient
    {
        private readonly ILogger<OmnivisionClient> _logger;
        private readonly HttpClient _httpClient;
        private readonly string _baseUrl;

        public OmnivisionClient(ILogger<OmnivisionClient> logger, HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
            _baseUrl = Environment.GetEnvironmentVariable("OMNIVISION_URL") ?? "http://omnivision:8080";
        }

        public async Task RecordEventAsync<T>(string eventType, T eventData, CancellationToken ct = default)
        {
            var payload = new
            {
                eventType,
                eventData,
                timestamp = DateTime.UtcNow,
                source = "MLG.AnomalyHunt"
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync($"{_baseUrl}/api/events/record", content, ct);
                response.EnsureSuccessStatusCode();
                _logger.LogInformation("Omnivision event recorded: {EventType}", eventType);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to record Omnivision event: {EventType}", eventType);
                throw;
            }
        }
    }
}

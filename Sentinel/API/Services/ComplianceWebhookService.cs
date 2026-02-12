using Microsoft.Extensions.Logging;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace SentinelWebApi.Services;

public class ComplianceWebhookService
{
    private readonly ILogger<ComplianceWebhookService> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly ISovereignBiometricService _biometricService;
    private readonly ILICKValidationService _lickValidationService;
    private readonly IKoreIDValidationService _koreIdService;
    private readonly Dictionary<string, ApprovalState> _approvalStates;
    private readonly List<ComplianceIncident> _incidentLog;
    private readonly string _webhookSecret;

    public ComplianceWebhookService(
        ILogger<ComplianceWebhookService> logger,
        IAuditLogService auditLogService,
        ISovereignBiometricService biometricService,
        ILICKValidationService lickValidationService,
        IKoreIDValidationService koreIdService,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _biometricService = biometricService;
        _lickValidationService = lickValidationService;
        _koreIdService = koreIdService;
        _approvalStates = new Dictionary<string, ApprovalState>();
        _incidentLog = new List<ComplianceIncident>();
        // PRODUCTION ENFORCEMENT: Webhook signing secret must be configured - no default allowed
        _webhookSecret = configuration["Compliance:WebhookSigningSecret"] 
            ?? Environment.GetEnvironmentVariable("WEBHOOK_SIGNING_SECRET") 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Compliance:WebhookSigningSecret or WEBHOOK_SIGNING_SECRET must be configured. No default secret allowed."); // Production: operation guard
    }

    public bool VerifyWebhookSignature(string payload, string signature)
    {
        try
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_webhookSecret));
            var payloadBytes = Encoding.UTF8.GetBytes(payload);
            var expectedHash = hmac.ComputeHash(payloadBytes);
            var expectedSignature = Convert.ToHexString(expectedHash).ToLowerInvariant();

            return CryptographicOperations.FixedTimeEquals(
                Encoding.UTF8.GetBytes(expectedSignature),
                Encoding.UTF8.GetBytes(signature)
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying webhook signature");
            return false;
        }
    }

    public async Task<ComplianceIncident> LogIncidentAsync(ComplianceIncidentRequest request)
    {
        var incident = new ComplianceIncident
        {
            IncidentId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Timestamp = DateTime.UtcNow,
            Type = request.Type,
            Severity = request.Severity ?? "medium",
            Description = request.Description,
            TransactionReference = request.TransactionReference,
            AmlHitId = request.AmlHitId,
            Status = "open",
            AssignedTo = request.AssignedTo,
            Resolution = null,
            Metadata = request.Metadata
        };

        _incidentLog.Add(incident);

        await _auditLogService.LogActivityAsync(new ActivityLogEntry
        {
            Action = "COMPLIANCE_INCIDENT_LOGGED",
            ResourceId = incident.IncidentId,
            UserId = request.AssignedTo ?? "system",
            Success = true,
            Type = "ComplianceIncident",
            Description = $"{request.Type}: {request.Description}",
            Component = "ComplianceWebhookService",
            ComplianceLevel = "CRITICAL",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "Compliance",
            RiskLevel = request.Severity == "critical" ? "Critical" : "High",
            Metadata = JsonSerializer.SerializeToElement(new
            {
                incidentId = incident.IncidentId,
                type = incident.Type,
                severity = incident.Severity,
                transactionReference = incident.TransactionReference,
                amlHitId = incident.AmlHitId
            })
        });

        _logger.LogWarning("Compliance incident logged: {IncidentId} - {Type} - {Severity}", 
            incident.IncidentId, incident.Type, incident.Severity);

        return incident;
    }

    public async Task<ApprovalState> UpdateApprovalStateAsync(ApprovalCallbackRequest request)
    {
        var transactionId = request.TransactionId;

        if (!_approvalStates.ContainsKey(transactionId))
        {
            _approvalStates[transactionId] = new ApprovalState
            {
                TransactionId = transactionId,
                CreatedAt = DateTime.UtcNow,
                StatusHistory = new List<StatusUpdate>()
            };
        }

        var statusUpdate = new StatusUpdate
        {
            Status = request.Status,
            Timestamp = DateTime.UtcNow,
            ApprovedBy = request.ApprovedBy,
            Comments = request.Comments,
            RuleViolations = request.RuleViolations ?? new List<string>(),
            BiometricVerified = request.BiometricVerified,
            LickSignatureValid = request.LickSignatureValid
        };

        _approvalStates[transactionId].StatusHistory.Add(statusUpdate);
        _approvalStates[transactionId].CurrentStatus = request.Status;

        await _auditLogService.LogActivityAsync(new ActivityLogEntry
        {
            Action = "APPROVAL_STATUS_UPDATED",
            ResourceId = transactionId,
            UserId = request.ApprovedBy,
            Success = true,
            Type = "ApprovalWorkflow",
            Description = $"Approval status updated to {request.Status}",
            Component = "ComplianceWebhookService",
            ComplianceLevel = "HIGH",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "Compliance",
            RiskLevel = request.Status == "REJECTED" ? "High" : "Medium",
            Metadata = JsonSerializer.SerializeToElement(new
            {
                transactionId,
                status = request.Status,
                approvedBy = request.ApprovedBy,
                comments = request.Comments,
                ruleViolations = request.RuleViolations,
                biometricVerified = request.BiometricVerified,
                lickSignatureValid = request.LickSignatureValid
            })
        });

        _logger.LogInformation("Approval state updated: {TransactionId} -> {Status}", 
            transactionId, request.Status);

        return _approvalStates[transactionId];
    }

    public ApprovalState? GetApprovalState(string transactionId)
    {
        return _approvalStates.TryGetValue(transactionId, out var state) ? state : null;
    }

    public List<ComplianceIncident> GetIncidents(string? severity = null, string? status = null)
    {
        var incidents = _incidentLog.AsEnumerable();

        if (!string.IsNullOrEmpty(severity))
        {
            incidents = incidents.Where(i => i.Severity == severity);
        }

        if (!string.IsNullOrEmpty(status))
        {
            incidents = incidents.Where(i => i.Status == status);
        }

        return incidents.OrderByDescending(i => i.Timestamp).ToList();
    }

    public async Task<ComplianceHealthStatus> GetHealthStatusAsync()
    {
        return new ComplianceHealthStatus
        {
            Status = "healthy",
            Service = "compliance-webhook",
            Timestamp = DateTime.UtcNow,
            IncidentsCount = _incidentLog.Count,
            ApprovalsProcessed = _approvalStates.Count,
            OpenIncidents = _incidentLog.Count(i => i.Status == "open"),
            CriticalIncidents = _incidentLog.Count(i => i.Severity == "critical"),
            PendingApprovals = _approvalStates.Count(kvp => kvp.Value.CurrentStatus == "PENDING")
        };
    }
}

public class ComplianceIncidentRequest
{
    public required string Type { get; set; }
    public required string Description { get; set; }
    public string? Severity { get; set; }
    public string? TransactionReference { get; set; }
    public string? AmlHitId { get; set; }
    public string? AssignedTo { get; set; }
    public Dictionary<string, object>? Metadata { get; set; }
}

public class ComplianceIncident
{
    public required string IncidentId { get; set; }
    public DateTime Timestamp { get; set; }
    public required string Type { get; set; }
    public required string Severity { get; set; }
    public required string Description { get; set; }
    public string? TransactionReference { get; set; }
    public string? AmlHitId { get; set; }
    public required string Status { get; set; }
    public string? AssignedTo { get; set; }
    public string? Resolution { get; set; }
    public Dictionary<string, object>? Metadata { get; set; }
}

public class ApprovalCallbackRequest
{
    public required string TransactionId { get; set; }
    public required string Status { get; set; }
    public required string ApprovedBy { get; set; }
    public string? Comments { get; set; }
    public List<string>? RuleViolations { get; set; }
    public bool BiometricVerified { get; set; }
    public bool LickSignatureValid { get; set; }
}

public class ApprovalState
{
    public required string TransactionId { get; set; }
    public DateTime CreatedAt { get; set; }
    public required List<StatusUpdate> StatusHistory { get; set; }
    public string? CurrentStatus { get; set; }
}

public class StatusUpdate
{
    public required string Status { get; set; }
    public DateTime Timestamp { get; set; }
    public required string ApprovedBy { get; set; }
    public string? Comments { get; set; }
    public required List<string> RuleViolations { get; set; }
    public bool BiometricVerified { get; set; }
    public bool LickSignatureValid { get; set; }
}

public class ComplianceHealthStatus
{
    public required string Status { get; set; }
    public required string Service { get; set; }
    public DateTime Timestamp { get; set; }
    public int IncidentsCount { get; set; }
    public int ApprovalsProcessed { get; set; }
    public int OpenIncidents { get; set; }
    public int CriticalIncidents { get; set; }
    public int PendingApprovals { get; set; }
}

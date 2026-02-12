using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// Sentinel SIEM service implementation for security monitoring and alerting.
/// Implements 6-tier escalation system with SOAR integration.
/// </summary>
public class SentinelService : ISentinelService
{
    private readonly ILogger<SentinelService> _logger;
    private readonly ISentinelAlertRepository _alertRepository;
    private readonly IAuditService _auditService;
    private readonly ISigningService _signingService;
    
    private static readonly Dictionary<SentinelAlertType, AlertSeverity> DefaultSeverities = new()
    {
        { SentinelAlertType.ILLEGAL_PROMOTION, AlertSeverity.CRITICAL },
        { SentinelAlertType.RECOGNITION_BYPASS, AlertSeverity.CRITICAL },
        { SentinelAlertType.STUCK_BACKLOG, AlertSeverity.HIGH },
        { SentinelAlertType.PRIVILEGED_OVERRIDE, AlertSeverity.HIGH },
        { SentinelAlertType.CAPITAL_SHOCK, AlertSeverity.CRITICAL },
        { SentinelAlertType.HASH_BREAK, AlertSeverity.CRITICAL },
        { SentinelAlertType.UNAUTHORIZED_ACCESS, AlertSeverity.HIGH },
        { SentinelAlertType.DUAL_CONTROL_VIOLATION, AlertSeverity.HIGH },
        { SentinelAlertType.SIGNING_THRESHOLD_BREACH, AlertSeverity.HIGH },
        { SentinelAlertType.AUDIT_TAMPERING, AlertSeverity.CRITICAL },
        { SentinelAlertType.LIQUIDITY_BREACH, AlertSeverity.HIGH },
        { SentinelAlertType.EXPOSURE_BREACH, AlertSeverity.HIGH }
    };
    
    public SentinelService(
        ILogger<SentinelService> logger,
        ISentinelAlertRepository alertRepository,
        IAuditService auditService,
        ISigningService signingService)
    {
        _logger = logger;
        _alertRepository = alertRepository;
        _auditService = auditService;
        _signingService = signingService;
    }
    
    public async Task<SentinelAlert> RaiseAlertAsync(SentinelAlertRequest request)
    {
        _logger.LogWarning("Raising Sentinel alert: {AlertType} - {Title}", request.AlertType, request.Title);
        
        var alert = new SentinelAlert
        {
            AlertReference = GenerateAlertReference(),
            AlertType = request.AlertType,
            Severity = request.Severity != default ? request.Severity : GetDefaultSeverity(request.AlertType),
            Title = request.Title,
            Description = request.Description,
            RelatedEntryId = request.RelatedEntryId,
            RelatedKoreId = request.RelatedKoreId,
            RelatedFacilityId = request.RelatedFacilityId,
            RelatedInstitutionId = request.RelatedInstitutionId,
            ActorId = request.ActorId,
            ActorName = request.ActorName,
            ActorIpAddress = request.ActorIpAddress,
            DetectionRule = request.DetectionRule,
            Status = AlertStatus.OPEN,
            Metadata = request.Metadata != null ? JsonSerializer.Serialize(request.Metadata) : null
        };
        
        alert.AlertHash = ComputeAlertHash(alert);
        
        if (request.InitialEvidence != null)
        {
            alert.Evidence.AddRange(request.InitialEvidence);
        }
        
        var createdAlert = await _alertRepository.CreateAlertAsync(alert);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ALERT_RAISED,
            ActorId = "SENTINEL",
            ActorName = "Sentinel SIEM",
            Description = $"Alert raised: {alert.AlertType} - {alert.Title}",
            NewValue = JsonSerializer.Serialize(new { alert.Id, alert.AlertReference, alert.AlertType, alert.Severity })
        });
        
        _logger.LogInformation("Sentinel alert created: {AlertReference}", alert.AlertReference);
        
        return createdAlert;
    }
    
    public async Task<SentinelAlert> AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy, string? comments = null)
    {
        var alert = await _alertRepository.GetAlertAsync(alertId);
        if (alert == null)
        {
            throw new InvalidOperationException($"Alert {alertId} not found");
        }
        
        alert.IsAcknowledged = true;
        alert.AcknowledgedBy = acknowledgedBy;
        alert.AcknowledgedAtUtc = DateTime.UtcNow;
        alert.Status = AlertStatus.ACKNOWLEDGED;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        var updatedAlert = await _alertRepository.UpdateAlertAsync(alert);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ALERT_ACKNOWLEDGED,
            ActorId = acknowledgedBy,
            ActorName = acknowledgedBy,
            Description = $"Alert acknowledged: {alert.AlertReference}",
            OldValue = AlertStatus.OPEN.ToString(),
            NewValue = AlertStatus.ACKNOWLEDGED.ToString()
        });
        
        _logger.LogInformation("Alert {AlertReference} acknowledged by {AcknowledgedBy}", alert.AlertReference, acknowledgedBy);
        
        return updatedAlert;
    }
    
    public async Task<SentinelAlert> ResolveAlertAsync(Guid alertId, string resolvedBy, string resolutionNotes)
    {
        var alert = await _alertRepository.GetAlertAsync(alertId);
        if (alert == null)
        {
            throw new InvalidOperationException($"Alert {alertId} not found");
        }
        
        alert.IsResolved = true;
        alert.ResolvedBy = resolvedBy;
        alert.ResolvedAtUtc = DateTime.UtcNow;
        alert.ResolutionNotes = resolutionNotes;
        alert.Status = AlertStatus.RESOLVED;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        var updatedAlert = await _alertRepository.UpdateAlertAsync(alert);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ALERT_RESOLVED,
            ActorId = resolvedBy,
            ActorName = resolvedBy,
            Description = $"Alert resolved: {alert.AlertReference} - {resolutionNotes}",
            OldValue = alert.Status.ToString(),
            NewValue = AlertStatus.RESOLVED.ToString()
        });
        
        _logger.LogInformation("Alert {AlertReference} resolved by {ResolvedBy}", alert.AlertReference, resolvedBy);
        
        return updatedAlert;
    }
    
    public async Task<SentinelAlert> MarkAsFalsePositiveAsync(Guid alertId, string markedBy, string reason)
    {
        var alert = await _alertRepository.GetAlertAsync(alertId);
        if (alert == null)
        {
            throw new InvalidOperationException($"Alert {alertId} not found");
        }
        
        alert.IsFalsePositive = true;
        alert.FalsePositiveReason = reason;
        alert.Status = AlertStatus.FALSE_POSITIVE;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        var updatedAlert = await _alertRepository.UpdateAlertAsync(alert);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EventType = AuditEventType.ALERT_DISMISSED,
            ActorId = markedBy,
            ActorName = markedBy,
            Description = $"Alert marked as false positive: {alert.AlertReference} - {reason}",
            OldValue = alert.Status.ToString(),
            NewValue = AlertStatus.FALSE_POSITIVE.ToString()
        });
        
        _logger.LogInformation("Alert {AlertReference} marked as false positive by {MarkedBy}", alert.AlertReference, markedBy);
        
        return updatedAlert;
    }
    
    public async Task<List<SentinelAlert>> GetActiveAlertsAsync()
    {
        return await _alertRepository.GetActiveAlertsAsync();
    }
    
    public async Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType)
    {
        return await _alertRepository.GetAlertsByTypeAsync(alertType);
    }
    
    public async Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity)
    {
        return await _alertRepository.GetAlertsBySeverityAsync(severity);
    }
    
    public async Task AddEvidenceAsync(Guid alertId, AlertEvidence evidence)
    {
        evidence.CollectedAtUtc = DateTime.UtcNow;
        evidence.EvidenceHash = ComputeEvidenceHash(evidence);
        
        await _alertRepository.AddEvidenceAsync(evidence);
        
        _logger.LogInformation("Evidence added to alert {AlertId}: {EvidenceType}", alertId, evidence.EvidenceType);
    }
    
    public async Task<SoarAction> ExecuteSoarActionAsync(Guid alertId, SoarActionType actionType, string initiatedBy, Dictionary<string, string>? parameters = null)
    {
        _logger.LogInformation("Executing SOAR action {ActionType} for alert {AlertId}", actionType, alertId);
        
        var action = new SoarAction
        {
            AlertId = alertId,
            ActionType = actionType,
            ActionName = GetActionName(actionType),
            ActionDescription = GetActionDescription(actionType),
            Status = SoarActionStatus.PENDING,
            InitiatedAtUtc = DateTime.UtcNow,
            InitiatedBy = initiatedBy,
            InputParameters = parameters != null ? JsonSerializer.Serialize(parameters) : null
        };
        
        await _alertRepository.AddSoarActionAsync(action);
        
        action.Status = SoarActionStatus.IN_PROGRESS;
        await _alertRepository.UpdateSoarActionAsync(action);
        
        return action;
    }
    
    public async Task<List<SoarAction>> GetPendingActionsAsync()
    {
        var alerts = await _alertRepository.GetActiveAlertsAsync();
        var pendingActions = new List<SoarAction>();
        
        foreach (var alert in alerts)
        {
            var actions = await _alertRepository.GetActionsForAlertAsync(alert.Id);
            pendingActions.AddRange(actions.Where(a => a.Status == SoarActionStatus.PENDING || a.Status == SoarActionStatus.IN_PROGRESS));
        }
        
        return pendingActions;
    }
    
    public async Task<SoarAction> CompleteActionAsync(Guid actionId, string completedBy, string result)
    {
        var alerts = await _alertRepository.GetActiveAlertsAsync();
        SoarAction? action = null;
        
        foreach (var alert in alerts)
        {
            var actions = await _alertRepository.GetActionsForAlertAsync(alert.Id);
            action = actions.FirstOrDefault(a => a.Id == actionId);
            if (action != null) break;
        }
        
        if (action == null)
        {
            throw new InvalidOperationException($"Action {actionId} not found");
        }
        
        action.Status = SoarActionStatus.COMPLETED;
        action.CompletedAtUtc = DateTime.UtcNow;
        action.CompletedBy = completedBy;
        action.ActionResult = result;
        
        return await _alertRepository.UpdateSoarActionAsync(action);
    }
    
    public async Task<SoarAction> FailActionAsync(Guid actionId, string errorMessage)
    {
        var alerts = await _alertRepository.GetActiveAlertsAsync();
        SoarAction? action = null;
        
        foreach (var alert in alerts)
        {
            var actions = await _alertRepository.GetActionsForAlertAsync(alert.Id);
            action = actions.FirstOrDefault(a => a.Id == actionId);
            if (action != null) break;
        }
        
        if (action == null)
        {
            throw new InvalidOperationException($"Action {actionId} not found");
        }
        
        action.Status = SoarActionStatus.FAILED;
        action.ErrorMessage = errorMessage;
        action.RetryCount++;
        
        if (action.RetryCount < action.MaxRetries)
        {
            action.Status = SoarActionStatus.PENDING;
        }
        
        return await _alertRepository.UpdateSoarActionAsync(action);
    }
    
    public async Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule)
    {
        rule.RuleId = $"RULE-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}";
        return await _alertRepository.CreateDetectionRuleAsync(rule);
    }
    
    public async Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule)
    {
        return await _alertRepository.UpdateDetectionRuleAsync(rule);
    }
    
    public async Task<List<SentinelDetectionRule>> GetActiveRulesAsync()
    {
        return await _alertRepository.GetActiveDetectionRulesAsync();
    }
    
    public async Task EvaluateRulesAsync(LedgerEntry entry)
    {
        var rules = await GetActiveRulesAsync();
        
        foreach (var rule in rules)
        {
            var triggered = await EvaluateRuleAsync(rule, entry);
            if (triggered)
            {
                await RaiseAlertAsync(new SentinelAlertRequest
                {
                    AlertType = rule.AlertType,
                    Severity = rule.DefaultSeverity,
                    Title = $"Detection Rule Triggered: {rule.RuleName}",
                    Description = rule.RuleDescription,
                    RelatedEntryId = entry.Id,
                    RelatedKoreId = entry.KoreId,
                    DetectionRule = rule.RuleId
                });
            }
        }
    }
    
    public async Task<SentinelHealthStatus> GetHealthStatusAsync()
    {
        var activeAlerts = await GetActiveAlertsAsync();
        var activeRules = await GetActiveRulesAsync();
        var pendingActions = await GetPendingActionsAsync();
        
        var status = new SentinelHealthStatus
        {
            IsHealthy = true,
            ActiveAlerts = activeAlerts.Count,
            CriticalAlerts = activeAlerts.Count(a => a.Severity == AlertSeverity.CRITICAL),
            PendingActions = pendingActions.Count,
            ActiveRules = activeRules.Count,
            LastRuleEvaluationUtc = DateTime.UtcNow,
            LastAlertUtc = activeAlerts.OrderByDescending(a => a.CreatedAtUtc).FirstOrDefault()?.CreatedAtUtc ?? DateTime.MinValue
        };
        
        status.AlertsByType = activeAlerts
            .GroupBy(a => a.AlertType)
            .ToDictionary(g => g.Key, g => g.Count());
        
        status.AlertsBySeverity = activeAlerts
            .GroupBy(a => a.Severity)
            .ToDictionary(g => g.Key, g => g.Count());
        
        if (status.CriticalAlerts > 0)
        {
            status.IsHealthy = false;
        }
        
        return status;
    }
    
    private async Task<bool> EvaluateRuleAsync(SentinelDetectionRule rule, LedgerEntry entry)
    {
        return rule.AlertType switch
        {
            SentinelAlertType.ILLEGAL_PROMOTION => await EvaluateIllegalPromotionAsync(entry),
            SentinelAlertType.RECOGNITION_BYPASS => await EvaluateRecognitionBypassAsync(entry),
            SentinelAlertType.STUCK_BACKLOG => await EvaluateStuckBacklogAsync(entry),
            SentinelAlertType.HASH_BREAK => await EvaluateHashBreakAsync(entry),
            SentinelAlertType.CAPITAL_SHOCK => await EvaluateCapitalShockAsync(entry),
            _ => false
        };
    }
    
    private Task<bool> EvaluateIllegalPromotionAsync(LedgerEntry entry)
    {
        if (entry.PromotionState == PromotionState.PROMOTED && entry.RecognitionState != RecognitionState.FULL)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        if (entry.PromotionState == PromotionState.SETTLED && entry.PromotedAtUtc == null)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        return Task.FromResult(false); // Production: sync result wrapped
    }
    
    private Task<bool> EvaluateRecognitionBypassAsync(LedgerEntry entry)
    {
        if (entry.PromotionState >= PromotionState.LEGALLY_PENDING && entry.RecognitionState == RecognitionState.UNRECOGNIZED)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        return Task.FromResult(false); // Production: sync result wrapped
    }
    
    private Task<bool> EvaluateStuckBacklogAsync(LedgerEntry entry)
    {
        if (entry.PromotionState == PromotionState.EVENT && entry.CreatedAtUtc < DateTime.UtcNow.AddHours(-24))
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        if (entry.PromotionState == PromotionState.RECOGNIZED && entry.RecognizedAtUtc < DateTime.UtcNow.AddHours(-12))
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        return Task.FromResult(false); // Production: sync result wrapped
    }
    
    private Task<bool> EvaluateHashBreakAsync(LedgerEntry entry)
    {
        if (string.IsNullOrEmpty(entry.EntryHash))
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }
        
        var computedHash = ComputeEntryHash(entry);
        if (computedHash != entry.EntryHash)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        return Task.FromResult(false); // Production: sync result wrapped
    }
    
    private Task<bool> EvaluateCapitalShockAsync(LedgerEntry entry)
    {
        if (entry.CapitalImpact?.ImpactClass == CapitalImpactClass.MAXIMUM)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        if (entry.CapitalImpact?.StressTestResults?.Any(s => !s.PassesThreshold) == true)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }
        
        return Task.FromResult(false); // Production: sync result wrapped
    }
    
    private static string GenerateAlertReference()
    {
        return $"SENT-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8].ToUpperInvariant()}";
    }
    
    private static AlertSeverity GetDefaultSeverity(SentinelAlertType alertType)
    {
        return DefaultSeverities.TryGetValue(alertType, out var severity) ? severity : AlertSeverity.MEDIUM;
    }
    
    private static string ComputeAlertHash(SentinelAlert alert)
    {
        var data = $"{alert.AlertType}|{alert.Title}|{alert.RelatedEntryId}|{alert.CreatedAtUtc:O}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
    
    private static string ComputeEvidenceHash(AlertEvidence evidence)
    {
        var data = $"{evidence.EvidenceType}|{evidence.EvidenceData}|{evidence.CollectedAtUtc:O}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
    
    private static string ComputeEntryHash(LedgerEntry entry)
    {
        var data = $"{entry.Id}|{entry.KoreId}|{entry.Amount}|{entry.Currency}|{entry.SourceAccountId}|{entry.TargetAccountId}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
    
    private static string GetActionName(SoarActionType actionType)
    {
        return actionType switch
        {
            SoarActionType.QUARANTINE_TX => "Quarantine Transaction",
            SoarActionType.FREEZE_PROMOTIONS => "Freeze Promotions",
            SoarActionType.EVIDENCE_BUNDLE => "Generate Evidence Bundle",
            SoarActionType.APPROVAL_WORKFLOW => "Initiate Approval Workflow",
            SoarActionType.SOC_NOTIFICATION => "Send SOC Notification",
            SoarActionType.ESCALATE_COMPLIANCE => "Escalate to Compliance",
            SoarActionType.ESCALATE_LEGAL => "Escalate to Legal",
            SoarActionType.ESCALATE_EXECUTIVE => "Escalate to Executive",
            SoarActionType.REGULATORY_REPORT => "Generate Regulatory Report",
            SoarActionType.INITIATE_ROLLBACK => "Initiate Rollback",
            SoarActionType.LOCK_ACCOUNT => "Lock Account",
            SoarActionType.SUSPEND_USER => "Suspend User",
            _ => actionType.ToString()
        };
    }
    
    private static string GetActionDescription(SoarActionType actionType)
    {
        return actionType switch
        {
            SoarActionType.QUARANTINE_TX => "Isolate transaction from normal processing flow",
            SoarActionType.FREEZE_PROMOTIONS => "Halt all promotion activities for affected entries",
            SoarActionType.EVIDENCE_BUNDLE => "Compile comprehensive evidence package for investigation",
            SoarActionType.APPROVAL_WORKFLOW => "Route to appropriate approvers for manual review",
            SoarActionType.SOC_NOTIFICATION => "Alert Security Operations Center",
            SoarActionType.ESCALATE_COMPLIANCE => "Escalate to Compliance team for review",
            SoarActionType.ESCALATE_LEGAL => "Escalate to Legal team for assessment",
            SoarActionType.ESCALATE_EXECUTIVE => "Escalate to Executive leadership",
            SoarActionType.REGULATORY_REPORT => "Prepare regulatory submission package",
            SoarActionType.INITIATE_ROLLBACK => "Begin transaction reversal process",
            SoarActionType.LOCK_ACCOUNT => "Prevent further account activity",
            SoarActionType.SUSPEND_USER => "Disable user access pending investigation",
            _ => "Execute automated response action"
        };
    }
}

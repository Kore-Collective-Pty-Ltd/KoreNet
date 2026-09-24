using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Sentinel SIEM service interface for security monitoring and alerting.
/// </summary>
public interface ISentinelService
{
    Task<SentinelAlert> RaiseAlertAsync(SentinelAlertRequest request);
    Task<SentinelAlert> AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy, string? comments = null);
    Task<SentinelAlert> ResolveAlertAsync(Guid alertId, string resolvedBy, string resolutionNotes);
    Task<SentinelAlert> MarkAsFalsePositiveAsync(Guid alertId, string markedBy, string reason);
    Task<List<SentinelAlert>> GetActiveAlertsAsync();
    Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType);
    Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity);
    Task AddEvidenceAsync(Guid alertId, AlertEvidence evidence);
    Task<SoarAction> ExecuteSoarActionAsync(Guid alertId, SoarActionType actionType, string initiatedBy, Dictionary<string, string>? parameters = null);
    Task<List<SoarAction>> GetPendingActionsAsync();
    Task<SoarAction> CompleteActionAsync(Guid actionId, string completedBy, string result);
    Task<SoarAction> FailActionAsync(Guid actionId, string errorMessage);
    Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule);
    Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule);
    Task<List<SentinelDetectionRule>> GetActiveRulesAsync();
    Task EvaluateRulesAsync(LedgerEntry entry);
    Task<SentinelHealthStatus> GetHealthStatusAsync();
}

/// <summary>
/// Request to raise a Sentinel alert.
/// </summary>
public class SentinelAlertRequest
{
    public SentinelAlertType AlertType { get; set; }
    public AlertSeverity Severity { get; set; }
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public Guid? RelatedEntryId { get; set; }
    public string? RelatedKoreId { get; set; }
    public Guid? RelatedFacilityId { get; set; }
    public Guid? RelatedInstitutionId { get; set; }
    public string? ActorId { get; set; }
    public string? ActorName { get; set; }
    public string? ActorIpAddress { get; set; }
    public string? DetectionRule { get; set; }
    public List<AlertEvidence>? InitialEvidence { get; set; }
    public Dictionary<string, string>? Metadata { get; set; }
}

/// <summary>
/// Sentinel health status.
/// </summary>
public class SentinelHealthStatus
{
    public bool IsHealthy { get; set; }
    public int ActiveAlerts { get; set; }
    public int CriticalAlerts { get; set; }
    public int PendingActions { get; set; }
    public int ActiveRules { get; set; }
    public DateTime LastRuleEvaluationUtc { get; set; }
    public DateTime LastAlertUtc { get; set; }
    public Dictionary<SentinelAlertType, int> AlertsByType { get; set; } = new();
    public Dictionary<AlertSeverity, int> AlertsBySeverity { get; set; } = new();
}

/// <summary>
/// Logic Apps SOAR service interface for automated response orchestration.
/// </summary>
public interface ISoarService
{
    Task<SoarAction> QuarantineTransactionAsync(Guid entryId, string initiatedBy, string reason);
    Task<SoarAction> FreezePromotionsAsync(Guid? facilityId, string initiatedBy, string reason);
    Task<SoarAction> GenerateEvidenceBundleAsync(Guid alertId, string initiatedBy);
    Task<SoarAction> InitiateApprovalWorkflowAsync(Guid entryId, string workflowType, string initiatedBy);
    Task<SoarAction> SendSocNotificationAsync(Guid alertId, string channel, string initiatedBy);
    Task<SoarAction> EscalateToComplianceAsync(Guid alertId, string initiatedBy, string reason);
    Task<SoarAction> EscalateToLegalAsync(Guid alertId, string initiatedBy, string reason);
    Task<SoarAction> EscalateToExecutiveAsync(Guid alertId, string initiatedBy, string reason);
    Task<SoarAction> GenerateRegulatoryReportAsync(Guid alertId, string reportType, string initiatedBy);
    Task<SoarAction> InitiateRollbackAsync(Guid entryId, string initiatedBy, string reason);
    Task<SoarAction> LockAccountAsync(string accountId, string initiatedBy, string reason);
    Task<SoarAction> SuspendUserAsync(string userId, string initiatedBy, string reason);
    Task<List<SoarPlaybook>> GetAvailablePlaybooksAsync();
    Task<SoarAction> ExecutePlaybookAsync(string playbookId, Guid alertId, string initiatedBy, Dictionary<string, string>? parameters = null);
}

/// <summary>
/// SOAR playbook definition.
/// </summary>
public class SoarPlaybook
{
    public string PlaybookId { get; set; } = string.Empty;
    public string PlaybookName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Version { get; set; } = "1.0.0";
    public List<SentinelAlertType> ApplicableAlertTypes { get; set; } = new();
    public List<SoarActionType> Actions { get; set; } = new();
    public bool RequiresApproval { get; set; }
    public List<InstitutionalRole> RequiredApprovalRoles { get; set; } = new();
    public bool IsEnabled { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; }
    public DateTime? ModifiedAtUtc { get; set; }
}

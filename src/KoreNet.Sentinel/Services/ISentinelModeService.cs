using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// Service for managing Sentinel operational modes.
/// Supports Observer, Active, Forensic, and Autonomous modes.
/// </summary>
public interface ISentinelModeService
{
    /// <summary>
    /// Gets the current operational mode.
    /// </summary>
    Task<SentinelMode> GetCurrentModeAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the current mode configuration.
    /// </summary>
    Task<SentinelModeConfig> GetModeConfigAsync(CancellationToken ct = default);

    /// <summary>
    /// Changes the operational mode.
    /// </summary>
    Task<ChangeModeResult> ChangeModeAsync(ChangeModeRequest request, CancellationToken ct = default);

    /// <summary>
    /// Gets the current status report.
    /// </summary>
    Task<SentinelStatusReport> GetStatusReportAsync(CancellationToken ct = default);

    /// <summary>
    /// Validates if an action is allowed under current mode and policy.
    /// </summary>
    Task<bool> IsActionAllowedAsync(string actionType, int? escalationTier = null, CancellationToken ct = default);
}

/// <summary>
/// Service for detecting anomalies in transactions.
/// </summary>
public interface IAnomalyDetectionService
{
    /// <summary>
    /// Detects anomalies for a specific transaction.
    /// </summary>
    Task<DetectAnomalyResult> DetectAnomalyAsync(DetectAnomalyRequest request, CancellationToken ct = default);

    /// <summary>
    /// Detects non-posting anomalies (funds arrived but not posted).
    /// </summary>
    Task<DetectAnomalyResult> DetectNonPostingAsync(string transactionId, string vaultId, string epochId, CancellationToken ct = default);

    /// <summary>
    /// Detects soft lock anomalies (funds locked without clear reason).
    /// </summary>
    Task<DetectAnomalyResult> DetectSoftLockAsync(string transactionId, string vaultId, string epochId, CancellationToken ct = default);

    /// <summary>
    /// Detects availability suppression (funds visible but not available).
    /// </summary>
    Task<DetectAnomalyResult> DetectAvailabilitySuppressionAsync(string transactionId, string vaultId, string epochId, CancellationToken ct = default);

    /// <summary>
    /// Runs a full anomaly scan for a vault.
    /// </summary>
    Task<List<DetectedAnomaly>> ScanVaultForAnomaliesAsync(string vaultId, string epochId, CancellationToken ct = default);

    /// <summary>
    /// Gets all active anomalies.
    /// </summary>
    Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default);

    /// <summary>
    /// Acknowledges an anomaly.
    /// </summary>
    Task<bool> AcknowledgeAnomalyAsync(string anomalyId, string acknowledgedBy, CancellationToken ct = default);

    /// <summary>
    /// Resolves an anomaly.
    /// </summary>
    Task<bool> ResolveAnomalyAsync(string anomalyId, string resolvedBy, string resolution, CancellationToken ct = default);
}

/// <summary>
/// Service for generating ops packs in Active mode.
/// </summary>
public interface IOpsPackGeneratorService
{
    /// <summary>
    /// Generates an ops pack for an anomaly.
    /// </summary>
    Task<GenerateOpsPackResult> GenerateOpsPackAsync(GenerateOpsPackRequest request, CancellationToken ct = default);

    /// <summary>
    /// Generates a technical inquiry pack.
    /// </summary>
    Task<OpsPack> GenerateTechnicalInquiryPackAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Generates an ops evidence pack.
    /// </summary>
    Task<OpsPack> GenerateOpsEvidencePackAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Generates a compliance notice pack.
    /// </summary>
    Task<OpsPack> GenerateComplianceNoticePackAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Generates an executive brief pack.
    /// </summary>
    Task<OpsPack> GenerateExecutiveBriefPackAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Generates a regulatory readiness pack.
    /// </summary>
    Task<OpsPack> GenerateRegulatoryReadinessPackAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Gets an ops pack by ID.
    /// </summary>
    Task<OpsPack?> GetOpsPackAsync(string opsPackId, CancellationToken ct = default);

    /// <summary>
    /// Gets all ops packs for an anomaly.
    /// </summary>
    Task<List<OpsPack>> GetOpsPacksForAnomalyAsync(string anomalyId, CancellationToken ct = default);
}

/// <summary>
/// Service for autonomous policy-bounded execution.
/// </summary>
public interface IAutonomousExecutionService
{
    /// <summary>
    /// Executes autonomous actions for detected anomalies within policy boundaries.
    /// </summary>
    Task<AutonomousExecutionResult> ExecuteAutonomousActionsAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Checks if autonomous escalation is allowed for the given tier.
    /// </summary>
    Task<bool> CanAutoEscalateAsync(int currentTier, CancellationToken ct = default);

    /// <summary>
    /// Executes autonomous escalation to the next tier.
    /// </summary>
    Task<AutonomousEscalationResult> AutoEscalateAsync(string anomalyId, string reason, CancellationToken ct = default);

    /// <summary>
    /// Requests human gate approval for tier 5 escalation.
    /// </summary>
    Task<HumanGateRequest> RequestHumanGateApprovalAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Processes human gate approval.
    /// </summary>
    Task<bool> ProcessHumanGateApprovalAsync(string requestId, string approvedBy, CancellationToken ct = default);
}

/// <summary>
/// Result of autonomous execution.
/// </summary>
public class AutonomousExecutionResult
{
    public bool Success { get; set; }
    public string AnomalyId { get; set; } = string.Empty;
    public List<string> ActionsExecuted { get; set; } = new();
    public bool EscalationTriggered { get; set; }
    public int? NewEscalationTier { get; set; }
    public bool HumanGateRequired { get; set; }
    public string? HumanGateRequestId { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Result of autonomous escalation.
/// </summary>
public class AutonomousEscalationResult
{
    public bool Success { get; set; }
    public int PreviousTier { get; set; }
    public int NewTier { get; set; }
    public bool HumanGateRequired { get; set; }
    public string? HumanGateRequestId { get; set; }
    public string? OpsPackId { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Human gate approval request.
/// </summary>
public class HumanGateRequest
{
    public string RequestId { get; set; } = string.Empty;
    public string AnomalyId { get; set; } = string.Empty;
    public int RequestedTier { get; set; }
    public string RequiredActor { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiresAtUtc { get; set; }
    public bool IsApproved { get; set; }
    public string? ApprovedBy { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
}

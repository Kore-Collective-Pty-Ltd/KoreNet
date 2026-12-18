using System;
using System.Collections.Generic;

namespace Sentinel.Inbound.Module.Services.ShadowMode;

/// <summary>
/// Configuration for Sentinel Shadow Mode (Phase A - Dry Run).
/// Shadow Mode allows all Sentinel triggers to execute and log without enforcement.
/// Duration: 24-72 hours maximum.
/// </summary>
public class ShadowModeConfig
{
    /// <summary>
    /// Whether Shadow Mode is currently enabled.
    /// </summary>
    public bool Enabled { get; set; } = false;

    /// <summary>
    /// When Shadow Mode was activated.
    /// </summary>
    public DateTime? ActivatedAtUtc { get; set; }

    /// <summary>
    /// When Shadow Mode will automatically expire (max 72 hours from activation).
    /// </summary>
    public DateTime? ExpiresAtUtc { get; set; }

    /// <summary>
    /// Minimum duration in hours (24 hours).
    /// </summary>
    public int MinDurationHours { get; set; } = 24;

    /// <summary>
    /// Maximum duration in hours (72 hours).
    /// </summary>
    public int MaxDurationHours { get; set; } = 72;

    /// <summary>
    /// Exit criteria tracking.
    /// </summary>
    public ShadowModeExitCriteria ExitCriteria { get; set; } = new();

    /// <summary>
    /// Evidence storage configuration.
    /// </summary>
    public ShadowModeEvidenceConfig Evidence { get; set; } = new();

    /// <summary>
    /// Notification configuration for shadow mode events.
    /// </summary>
    public ShadowModeNotificationConfig Notifications { get; set; } = new();
}

/// <summary>
/// Exit criteria for transitioning from Shadow Mode to Live-Fire.
/// All three criteria must be met at least once before transition is allowed.
/// </summary>
public class ShadowModeExitCriteria
{
    /// <summary>
    /// ACK-without-POST: Bank acknowledged receipt but funds not posted to customer ledger.
    /// </summary>
    public ExitCriterionStatus AckWithoutPost { get; set; } = new()
    {
        Name = "ACK_WITHOUT_POST",
        Description = "Bank acknowledged receipt but funds not posted to customer ledger",
        RequiredCount = 1
    };

    /// <summary>
    /// Visibility mismatch: Funds visible in one system but not another.
    /// </summary>
    public ExitCriterionStatus VisibilityMismatch { get; set; } = new()
    {
        Name = "VISIBILITY_MISMATCH",
        Description = "Funds visible in one system but not another",
        RequiredCount = 1
    };

    /// <summary>
    /// Spendability block without legal hold: Funds blocked without formal legal freeze.
    /// </summary>
    public ExitCriterionStatus SpendabilityBlockWithoutLegalHold { get; set; } = new()
    {
        Name = "SPENDABILITY_BLOCK_WITHOUT_LEGAL_HOLD",
        Description = "Funds blocked from spending without formal legal freeze notice",
        RequiredCount = 1
    };

    /// <summary>
    /// Check if all exit criteria have been met.
    /// </summary>
    public bool AllCriteriaMet =>
        AckWithoutPost.IsMet &&
        VisibilityMismatch.IsMet &&
        SpendabilityBlockWithoutLegalHold.IsMet;

    /// <summary>
    /// Get summary of exit criteria status.
    /// </summary>
    public ExitCriteriaSummary GetSummary() => new()
    {
        AckWithoutPostMet = AckWithoutPost.IsMet,
        AckWithoutPostCount = AckWithoutPost.DetectedCount,
        VisibilityMismatchMet = VisibilityMismatch.IsMet,
        VisibilityMismatchCount = VisibilityMismatch.DetectedCount,
        SpendabilityBlockMet = SpendabilityBlockWithoutLegalHold.IsMet,
        SpendabilityBlockCount = SpendabilityBlockWithoutLegalHold.DetectedCount,
        AllCriteriaMet = AllCriteriaMet,
        ReadyForLiveFire = AllCriteriaMet
    };
}

/// <summary>
/// Status tracking for a single exit criterion.
/// </summary>
public class ExitCriterionStatus
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public int RequiredCount { get; set; } = 1;
    public int DetectedCount { get; set; } = 0;
    public DateTime? FirstDetectedAtUtc { get; set; }
    public DateTime? LastDetectedAtUtc { get; set; }
    public List<string> DetectedIncidentIds { get; set; } = new();

    public bool IsMet => DetectedCount >= RequiredCount;

    public void RecordDetection(string incidentId)
    {
        var now = DateTime.UtcNow;
        DetectedCount++;
        LastDetectedAtUtc = now;
        FirstDetectedAtUtc ??= now;
        if (!DetectedIncidentIds.Contains(incidentId))
        {
            DetectedIncidentIds.Add(incidentId);
        }
    }
}

/// <summary>
/// Summary of exit criteria status for API responses.
/// </summary>
public class ExitCriteriaSummary
{
    public bool AckWithoutPostMet { get; set; }
    public int AckWithoutPostCount { get; set; }
    public bool VisibilityMismatchMet { get; set; }
    public int VisibilityMismatchCount { get; set; }
    public bool SpendabilityBlockMet { get; set; }
    public int SpendabilityBlockCount { get; set; }
    public bool AllCriteriaMet { get; set; }
    public bool ReadyForLiveFire { get; set; }
}

/// <summary>
/// Evidence storage configuration for Shadow Mode.
/// </summary>
public class ShadowModeEvidenceConfig
{
    /// <summary>
    /// Azure Blob Storage container for shadow mode evidence.
    /// </summary>
    public string ContainerName { get; set; } = "sentinel-shadow-evidence";

    /// <summary>
    /// Whether to generate evidence packs silently.
    /// </summary>
    public bool GenerateSilently { get; set; } = true;

    /// <summary>
    /// Retention period for shadow mode evidence in days.
    /// </summary>
    public int RetentionDays { get; set; } = 90;
}

/// <summary>
/// Notification configuration for Shadow Mode events.
/// </summary>
public class ShadowModeNotificationConfig
{
    /// <summary>
    /// Whether to send notifications when exit criteria are met.
    /// </summary>
    public bool NotifyOnExitCriteriaMet { get; set; } = true;

    /// <summary>
    /// Whether to send notifications when shadow mode expires.
    /// </summary>
    public bool NotifyOnExpiration { get; set; } = true;

    /// <summary>
    /// Email addresses to notify.
    /// </summary>
    public List<string> NotifyEmails { get; set; } = new() { "bryan@korenet.cloud" };

    /// <summary>
    /// Teams webhook URL for notifications.
    /// </summary>
    public string? TeamsWebhookUrl { get; set; }
}

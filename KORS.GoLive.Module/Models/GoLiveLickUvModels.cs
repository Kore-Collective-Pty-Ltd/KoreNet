namespace KORS.GoLive.Module.Models;

// ══════════════════════════════════════════════════════════════════
// LICK Integration Models
// ══════════════════════════════════════════════════════════════════

/// <summary>
/// A LICK signature generated for a specific Go-Live section with a specific variant.
/// </summary>
public class LickSectionSignature
{
    public int SectionNumber { get; set; }
    public string SectionName { get; set; } = string.Empty;
    public string Variant { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public string HmacSignature { get; set; } = string.Empty;
    public string SignerId { get; set; } = string.Empty;
    public string Timestamp { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
}

/// <summary>
/// Result of validating a LICK signature for a Go-Live section.
/// </summary>
public class LickSectionValidation
{
    public int SectionNumber { get; set; }
    public string Variant { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public string ValidationMethod { get; set; } = string.Empty;
    public string ComplianceLevel { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
}

/// <summary>
/// The full LICK variant matrix for all 19 Go-Live sections (1-16 + 17/18/19 for 6.5/6.6/6.7).
/// Each section is signed with its primary variant, critical sections (13-16) get all variants.
/// </summary>
public class LickVariantMatrix
{
    public string ReportId { get; set; } = string.Empty;
    public Dictionary<int, Dictionary<string, LickSectionSignature>> SectionSignatures { get; set; } = new();
    public int TotalVariantsUsed { get; set; }
    public int TotalSignaturesGenerated { get; set; }
    public LickMultiSigValidation MultiSigValidation { get; set; } = new();
    public DateTime GeneratedAt { get; set; }
}

/// <summary>
/// Result of validating multi-signatures across LICK variants.
/// </summary>
public class LickMultiSigValidation
{
    public bool IsValid { get; set; }
    public int RequiredThreshold { get; set; }
    public int ProvidedSignatures { get; set; }
    public int ValidSignatures { get; set; }
    public List<string> ValidVariants { get; set; } = new();
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
}

// ══════════════════════════════════════════════════════════════════
// UV Integration Models
// ══════════════════════════════════════════════════════════════════

/// <summary>
/// A UV event emitted for a Go-Live section (start or complete).
/// </summary>
public class UvSectionEvent
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public int SectionNumber { get; set; }
    public string SectionName { get; set; } = string.Empty;
    public bool Success { get; set; }
    public Dictionary<string, object> SectionData { get; set; } = new();
    public string LickSignature { get; set; } = string.Empty;
    public long Timestamp { get; set; }
    public List<string> TargetSystems { get; set; } = new();
    public int BroadcastCount { get; set; }
    public DateTime EmittedAt { get; set; }
}

/// <summary>
/// Summary of UV broadcast operations (e.g., corridor activations or report broadcast).
/// </summary>
public class UvBroadcastSummary
{
    public string BroadcastId { get; set; } = string.Empty;
    public int TotalEvents { get; set; }
    public int SuccessfulBroadcasts { get; set; }
    public int FailedBroadcasts { get; set; }
    public List<string> TargetSystems { get; set; } = new();
    public List<UvSectionEvent> Events { get; set; } = new();
    public DateTime BroadcastedAt { get; set; }
}

/// <summary>
/// UV event log for a specific Go-Live execution.
/// </summary>
public class UvGoLiveEventLog
{
    public string ReportId { get; set; } = string.Empty;
    public int TotalEvents { get; set; }
    public Dictionary<int, List<UvSectionEvent>> SectionEvents { get; set; } = new();
    public DateTime QueriedAt { get; set; }
}

/// <summary>
/// UV system health status.
/// </summary>
public class UvHealthStatus
{
    public bool IsHealthy { get; set; }
    public int TotalTargets { get; set; }
    public int HealthyTargets { get; set; }
    public int UnhealthyTargets { get; set; }
    public Dictionary<string, bool> TargetStatuses { get; set; } = new();
    public DateTime CheckedAt { get; set; }
}

// ══════════════════════════════════════════════════════════════════
// Service Bus Integration Models
// ══════════════════════════════════════════════════════════════════

/// <summary>
/// Tracks Service Bus publishing results for Go-Live pipeline events.
/// </summary>
public class ServiceBusPublishResult
{
    public string Topic { get; set; } = string.Empty;
    public string MessageId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime PublishedAt { get; set; }
}

/// <summary>
/// Summary of all Service Bus events published during a Go-Live execution.
/// </summary>
public class ServiceBusGoLiveSummary
{
    public string ReportId { get; set; } = string.Empty;
    public int TotalEventsPublished { get; set; }
    public int SuccessfulPublishes { get; set; }
    public int FailedPublishes { get; set; }
    public List<ServiceBusPublishResult> PublishResults { get; set; } = new();
    public List<string> TopicsUsed { get; set; } = new();
    public DateTime CompletedAt { get; set; }
}

// ══════════════════════════════════════════════════════════════════
// Graph API Integration Models
// ══════════════════════════════════════════════════════════════════

/// <summary>
/// Tracks Graph API email notification results for Go-Live events.
/// </summary>
public class GraphEmailNotificationResult
{
    public string NotificationType { get; set; } = string.Empty;
    public string Mailbox { get; set; } = string.Empty;
    public List<string> Recipients { get; set; } = new();
    public string Subject { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? MessageId { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime SentAt { get; set; }
}

/// <summary>
/// Summary of all Graph API email notifications sent during a Go-Live execution.
/// </summary>
public class GraphApiGoLiveSummary
{
    public string ReportId { get; set; } = string.Empty;
    public int TotalNotificationsSent { get; set; }
    public int SuccessfulNotifications { get; set; }
    public int FailedNotifications { get; set; }
    public List<GraphEmailNotificationResult> NotificationResults { get; set; } = new();
    public DateTime CompletedAt { get; set; }
}

// ══════════════════════════════════════════════════════════════════
// Cross-Validation Models
// ══════════════════════════════════════════════════════════════════

/// <summary>
/// Result of cross-validating LICK signatures, UV broadcasts, Service Bus events,
/// and Graph API notifications across all 19 Go-Live sections.
/// </summary>
public class GoLiveCrossValidationResult
{
    public string ReportId { get; set; } = string.Empty;
    public bool AllValid { get; set; }
    public LickVariantMatrix LickMatrix { get; set; } = new();
    public UvBroadcastSummary UvBroadcast { get; set; } = new();
    public ServiceBusGoLiveSummary ServiceBusSummary { get; set; } = new();
    public GraphApiGoLiveSummary GraphApiSummary { get; set; } = new();
    public int TotalLickSignatures { get; set; }
    public int TotalUvEvents { get; set; }
    public int TotalServiceBusMessages { get; set; }
    public int TotalGraphNotifications { get; set; }
    public DateTime ValidatedAt { get; set; }
}

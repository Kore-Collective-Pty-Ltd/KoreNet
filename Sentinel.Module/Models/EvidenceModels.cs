using Sentinel.Module.Enums;

namespace Sentinel.Module.Models;

/// <summary>
/// Request model for evidence ingestion.
/// </summary>
public class EvidenceIngestionRequest
{
    /// <summary>Transaction ID to associate evidence with</summary>
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence being ingested</summary>
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Source of the evidence</summary>
    public EvidenceSource Source { get; set; }

    /// <summary>Timestamp when evidence was observed externally</summary>
    public DateTime ObservedAt { get; set; }

    /// <summary>Raw payload bytes</summary>
    public byte[]? RawPayload { get; set; }

    /// <summary>Content type of the payload</summary>
    public string? ContentType { get; set; }

    /// <summary>External reference from the evidence</summary>
    public string? ExternalReference { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    public Guid CorrelationId { get; set; }

    /// <summary>Source IP address if from webhook/API</summary>
    public string? SourceIp { get; set; }

    /// <summary>User agent if from webhook/API</summary>
    public string? UserAgent { get; set; }

    /// <summary>Additional metadata</summary>
    public Dictionary<string, object>? Metadata { get; set; }
}

/// <summary>
/// Result of evidence ingestion operation.
/// </summary>
public class EvidenceIngestionResult
{
    /// <summary>Whether the ingestion was successful</summary>
    public bool Success { get; set; }

    /// <summary>ID of the created observation (if successful)</summary>
    public Guid? ObservationId { get; set; }

    /// <summary>Whether this was a duplicate (already existed)</summary>
    public bool IsDuplicate { get; set; }

    /// <summary>ID of the existing observation if duplicate</summary>
    public Guid? ExistingObservationId { get; set; }

    /// <summary>SHA-256 hash of the payload</summary>
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Whether the evidence qualifies for state transition</summary>
    public bool QualifiesForTransition { get; set; }

    /// <summary>State transition result if transition occurred</summary>
    public StateTransitionResult? TransitionResult { get; set; }

    /// <summary>Error message if failed</summary>
    public string? ErrorMessage { get; set; }

    /// <summary>Error code if failed</summary>
    public string? ErrorCode { get; set; }
}

/// <summary>
/// Result of state transition evaluation.
/// </summary>
public class StateTransitionResult
{
    /// <summary>Whether a transition occurred</summary>
    public bool TransitionOccurred { get; set; }

    /// <summary>Previous state before transition</summary>
    public TransactionState? PreviousState { get; set; }

    /// <summary>New state after transition</summary>
    public TransactionState? NewState { get; set; }

    /// <summary>ID of the state transition record</summary>
    public Guid? TransitionId { get; set; }

    /// <summary>Evidence ID that triggered the transition</summary>
    public Guid? TriggerEvidenceId { get; set; }

    /// <summary>Trigger description</summary>
    public string? Trigger { get; set; }

    /// <summary>New state version</summary>
    public int? NewStateVersion { get; set; }

    /// <summary>Error message if evaluation failed</summary>
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Parsed data from evidence (optional, non-binding).
/// </summary>
public class ParsedEvidenceData
{
    /// <summary>Parser used</summary>
    public string Parser { get; set; } = string.Empty;

    /// <summary>Parse timestamp</summary>
    public DateTime ParsedAt { get; set; }

    /// <summary>Extracted fields</summary>
    public Dictionary<string, object> Fields { get; set; } = new();

    /// <summary>Whether parsing was successful</summary>
    public bool Success { get; set; }

    /// <summary>Parse error if failed</summary>
    public string? Error { get; set; }
}

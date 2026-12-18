namespace KoreOps.PNR.Module.Models;

public enum PnrDomain
{
    Support,
    Dev,
    Payment,
    Release
}

public enum PnrGoLiveState
{
    NotArmed,
    Armed,
    Revoked
}

public sealed class PnrEventEnvelope
{
    public required string EventType { get; init; }
    public required Guid CorrelationId { get; init; }
    public required Guid CausationId { get; init; }
    public required string TenantId { get; init; }
    public DateTime EmittedAtUtc { get; init; } = DateTime.UtcNow;
    public object? Payload { get; init; }
}

public sealed class PnrGoLiveArmingRequest
{
    public required string SignedByName { get; set; }
    public required string SignedByRole { get; set; }
    public required string Signature { get; set; }
    public required string SignedDate { get; set; }
    public string? AttestationPromptHash { get; set; }
    public bool ConfirmShadowAttestation { get; set; }
}

public sealed class PnrGoLiveRevokeRequest
{
    public required string RevokedBy { get; set; }
    public required string Reason { get; set; }
}

public sealed class PnrGateEvaluateRequest
{
    public required string Domain { get; set; }
    public bool HasExplicitApproval { get; set; }
    public bool HasVerification { get; set; }
}

public sealed class PnrGoLiveArmingResult
{
    public bool Success { get; init; }
    public string? Error { get; init; }
    public bool Halted { get; init; }
    public Guid? CorrelationId { get; init; }
    public Guid? CausationId { get; init; }
    public string? ArmingId { get; init; }
    public PnrGoLiveState State { get; init; }
    public DateTime? ArmedAtUtc { get; init; }
    public bool EventBusPublished { get; init; }
    public bool CrmAnchored { get; init; }
    public bool CorridorsUnlocked { get; init; }
}

public sealed class PnrGoLiveStatus
{
    public PnrGoLiveState State { get; init; }
    public DateTime? ArmedAtUtc { get; init; }
    public string? ArmedBy { get; init; }
    public bool KillSwitchArmed { get; init; }
    public DateTime? KillSwitchArmedAtUtc { get; init; }
    public IReadOnlyList<string> AuthoritativeTopics { get; init; } = Array.Empty<string>();
    public bool CrmAnchored { get; init; }
    public string? CrmAnchoredStatus { get; init; }
    public DateTime? CrmAnchoredAtUtc { get; init; }
    public bool OracleProofAttached { get; init; }
    public string? OracleProofDetail { get; init; }
    public bool ShadowAttestationValid { get; init; }
    public IReadOnlyList<string> ShadowAttestationFailures { get; init; } = Array.Empty<string>();
}

public sealed class PnrShadowAttestationResult
{
    public bool IsValid { get; init; }
    public IReadOnlyList<string> Failures { get; init; } = Array.Empty<string>();

    /// <summary>Set when validity came from the quorum-gated drill bypass.</summary>
    public bool DrillBypassApproved { get; init; }

    /// <summary>Path of the verified SHADOW_RUN_EVIDENCE artifact, when used.</summary>
    public string? EvidenceArtifactPath { get; init; }

    /// <summary>runUtc of the verified evidence artifact, when used.</summary>
    public string? EvidenceRunUtc { get; init; }
}

public sealed class PnrExecutionGateResult
{
    public bool Allowed { get; init; }
    public string Reason { get; init; } = string.Empty;
    public PnrDomain? Domain { get; init; }
}

public sealed class PnrKillSwitchArmRequest
{
    public required string ArmedBy { get; init; }
    public required string Reason { get; init; }
}

public sealed class PnrKillSwitchRevokeRequest
{
    public required string RevokedBy { get; init; }
    public required string Reason { get; init; }
}

public sealed class PnrKillSwitchResult
{
    public bool Success { get; init; }
    public string? Error { get; init; }
    public Guid? CorrelationId { get; init; }
    public Guid? CausationId { get; init; }
    public bool KillSwitchArmed { get; init; }
    public bool GoLiveRevoked { get; init; }
    public bool EventBusPublished { get; init; }
    public bool CrmAnchored { get; init; }
    public DateTime? ArmedAtUtc { get; init; }
}

public sealed class PnrDay1AttestationRequest
{
    public required string AttestedBy { get; init; }
    public required string StabilitySummary { get; init; }
    public int IncidentCount { get; init; }
    public bool KillSwitchDrillConfirmed { get; init; }
    public IReadOnlyDictionary<string, string>? DomainConfidence { get; init; }
}

public sealed class PnrDay1AttestationResult
{
    public bool Success { get; init; }
    public string? Error { get; init; }
    public Guid? CorrelationId { get; init; }
    public string? AttestationId { get; init; }
    public bool EventBusPublished { get; init; }
    public DateTime? AttestedAtUtc { get; init; }
}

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
    public required string SignedByName { get; init; }
    public required string SignedByRole { get; init; }
    public required string Signature { get; init; }
    public required string SignedDate { get; init; }
    public string? AttestationPromptHash { get; init; }
    public bool ConfirmShadowAttestation { get; init; }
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
}

public sealed class PnrShadowAttestationResult
{
    public bool IsValid { get; init; }
    public IReadOnlyList<string> Failures { get; init; } = Array.Empty<string>();
}

public sealed class PnrExecutionGateResult
{
    public bool Allowed { get; init; }
    public string Reason { get; init; } = string.Empty;
    public PnrDomain? Domain { get; init; }
}

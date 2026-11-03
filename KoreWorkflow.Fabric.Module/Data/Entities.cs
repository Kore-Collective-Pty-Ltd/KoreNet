namespace KoreWorkflow.Fabric.Data;

public enum RunStatus
{
    Pending,
    AwaitingApproval,
    AwaitingSignature,
    Executing,
    Succeeded,
    DeadLettered,
    Rejected,
    Cancelled,
    Abandoned,
}

public enum GateKind
{
    Approval,
    Signing,
}

public enum GateStatus
{
    Open,
    Satisfied,
    Rejected,
    Cancelled,
}

public enum DeadLetterStatus
{
    Open,
    Retried,
    Discarded,
}

public sealed class ActionRegistration
{
    public string Key { get; set; } = "";
    public int Version { get; set; }
    public string DisplayName { get; set; } = "";
    public string Category { get; set; } = "";
    public string DescriptorJson { get; set; } = "";
    public bool Enabled { get; set; } = true;
    public DateTimeOffset RegisteredAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }
    public string? UpdatedBy { get; set; }
}

public sealed class WorkflowRun
{
    public Guid Id { get; set; }
    public string TenantId { get; set; } = "";
    public string ActionKey { get; set; } = "";
    public int ActionVersion { get; set; }
    public string? ElsaInstanceId { get; set; }
    public RunStatus Status { get; set; }
    public string CorrelationId { get; set; } = "";
    public string IdempotencyKey { get; set; } = "";
    public string InitiatedBy { get; set; } = "";
    public string ParametersJson { get; set; } = "{}";
    public string ParametersDigest { get; set; } = "";
    public string? Reason { get; set; }
    public string? ResultJson { get; set; }
    public string? LastError { get; set; }
    public int AttemptCount { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }
    public DateTimeOffset? CompletedAt { get; set; }
    public byte[] RowVersion { get; set; } = [];
}

public sealed class GateRequest
{
    public Guid Id { get; set; }
    public Guid RunId { get; set; }
    public string TenantId { get; set; } = "";
    public GateKind Kind { get; set; }
    public GateStatus Status { get; set; }
    public int RequiredCount { get; set; }
    public string RequiredRole { get; set; } = "";
    public string PayloadDigest { get; set; } = "";
    public string? BookmarkId { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? ClosedAt { get; set; }
    public byte[] RowVersion { get; set; } = [];
}

public sealed class GateDecision
{
    public Guid Id { get; set; }
    public Guid GateId { get; set; }
    public string Actor { get; set; } = "";
    public bool Approved { get; set; }
    public string? Comment { get; set; }
    public string? SignerKeyId { get; set; }
    public string? Signature { get; set; }
    public DateTimeOffset DecidedAt { get; set; }
}

public sealed class SignerKey
{
    public string Id { get; set; } = "";
    public string Owner { get; set; } = "";
    public string TenantId { get; set; } = "";
    public string PublicKeySpki { get; set; } = "";
    public bool Active { get; set; }
    public string? ActivatedBy { get; set; }
    public DateTimeOffset RegisteredAt { get; set; }
    public DateTimeOffset? ActivatedAt { get; set; }
    public DateTimeOffset? RevokedAt { get; set; }
}

public sealed class IdempotencyRecord
{
    public string TenantId { get; set; } = "";
    public string Key { get; set; } = "";
    public string RequestDigest { get; set; } = "";
    public Guid RunId { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
}

public sealed class ActionAttempt
{
    public long Id { get; set; }
    public Guid RunId { get; set; }
    public int AttemptNumber { get; set; }
    public DateTimeOffset StartedAt { get; set; }
    public DateTimeOffset? FinishedAt { get; set; }
    public string Outcome { get; set; } = "";
    public string? Error { get; set; }
}

public sealed class DeadLetter
{
    public Guid Id { get; set; }
    public Guid RunId { get; set; }
    public string TenantId { get; set; } = "";
    public string ActionKey { get; set; } = "";
    public DeadLetterStatus Status { get; set; }
    public string Error { get; set; } = "";
    public int Attempts { get; set; }
    public string? BookmarkId { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? ResolvedAt { get; set; }
    public string? ResolvedBy { get; set; }
    public byte[] RowVersion { get; set; } = [];
}

public sealed class OutboxMessage
{
    public long Id { get; set; }
    public Guid MessageId { get; set; }
    public string Topic { get; set; } = "";
    public string EventType { get; set; } = "";
    public string PayloadJson { get; set; } = "";
    public string CorrelationId { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? DispatchedAt { get; set; }
    public int DispatchAttempts { get; set; }
    public string? LastError { get; set; }
}

public sealed class AuditEntry
{
    public long Sequence { get; set; }
    public string TenantId { get; set; } = "";
    public Guid? RunId { get; set; }
    public string Actor { get; set; } = "";
    public string EventType { get; set; } = "";
    public string DetailJson { get; set; } = "{}";
    public string CorrelationId { get; set; } = "";
    public DateTimeOffset OccurredAt { get; set; }
    public string PreviousHash { get; set; } = "";
    public string Hash { get; set; } = "";
}

public sealed class UsedNonce
{
    public string Nonce { get; set; } = "";
    public DateTimeOffset ExpiresAt { get; set; }
}

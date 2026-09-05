namespace KoreNet.Common.Krpt;

/// <summary>
/// Canonical KRPT envelope. Every KRPT message across KoreNet and L.I.F.E. carries these fields.
/// Declared in config/krpt/canonical-trigger-catalog.json; see Scripts/krpt_discovery.py for
/// implementation state. This type is a contract only and performs no execution.
/// </summary>
public sealed record KrptEnvelope
{
    /// <summary>Canonical dotted trigger id, e.g. KRPT.TREASURY.MINT.EXECUTE.</summary>
    public required string TriggerId { get; init; }

    /// <summary>Unique identity of this individual KRPT message.</summary>
    public required string KrptId { get; init; }

    public required KrptKind Kind { get; init; }

    /// <summary>Registry domain id, e.g. TREASURY. Matches a domain in the canonical catalog.</summary>
    public required string Domain { get; init; }

    /// <summary>Schema version of this envelope instance, for replay-safe evolution.</summary>
    public required string Version { get; init; }

    public required string CorrelationId { get; init; }

    /// <summary>Id of the message that caused this one. Null only for a chain root.</summary>
    public string? CausationId { get; init; }

    /// <summary>
    /// Deduplication key for financially consequential operations. A repeat of the same key must
    /// return the original outcome rather than execute again.
    /// </summary>
    public required string IdempotencyKey { get; init; }

    public required KrptExecutionMode ExecutionMode { get; init; }

    public required KrptRisk Risk { get; init; }

    public required KrptAuthorization Authorization { get; init; }

    /// <summary>Provenance tier of the assertion carried here. Never widen without new evidence.</summary>
    public required KrptBoundary Boundary { get; init; }

    public string? ActorId { get; init; }
    public string? KoreId { get; init; }
    public string? OrganizationId { get; init; }
    public string? Jurisdiction { get; init; }

    public string? SourceSystem { get; init; }
    public string? SourceEventId { get; init; }

    public string? EntityId { get; init; }
    public string? EntityType { get; init; }
    public string? CurrentState { get; init; }
    public string? RequestedState { get; init; }

    public IReadOnlyList<string> EvidenceReferences { get; init; } = [];
    public IReadOnlyList<string> PolicyReferences { get; init; } = [];
    public IReadOnlyList<string> ExternalSystemReferences { get; init; } = [];

    public KrptRetryPolicy? RetryPolicy { get; init; }
    public TimeSpan? Timeout { get; init; }

    public int Priority { get; init; }
    public KrptSeverity Severity { get; init; } = KrptSeverity.Info;

    public string? AuditClassification { get; init; }
    public string? DataClassification { get; init; }

    public KrptOutcome Outcome { get; init; } = KrptOutcome.Pending;

    /// <summary>Set whenever <see cref="Outcome"/> is Failed. Never a free-text-only failure.</summary>
    public string? FailureCode { get; init; }

    public KrptReconciliationStatus ReconciliationStatus { get; init; } = KrptReconciliationStatus.NotReconciled;

    public required DateTimeOffset CreatedAt { get; init; }
    public DateTimeOffset? UpdatedAt { get; init; }
}

public sealed record KrptRetryPolicy
{
    public required int MaxAttempts { get; init; }
    public required TimeSpan InitialBackoff { get; init; }
    public double BackoffMultiplier { get; init; } = 2.0;
    public TimeSpan? MaxBackoff { get; init; }
}

public enum KrptKind
{
    Command,
    Event,
    Trigger,
    Policy,
    Workflow,
    Saga,
    Compensation,
    Alert,
    Escalation,
    Approval,
    Reconciliation,
}

/// <summary>
/// Execution mode is never inferred from deployment state. Absent an explicit declaration the
/// effective mode is <see cref="Observe"/>, which is why it is the zero value.
/// </summary>
public enum KrptExecutionMode
{
    Observe = 0,
    Mirror,
    Validate,
    Reconcile,
    Propose,
    ApprovalRequired,
    ControlledExecution,
    LiveExecution,
    EmergencyStop,
}

public enum KrptRisk
{
    Low,
    Medium,
    High,
    Critical,
}

public enum KrptAuthorization
{
    None,
    Service,
    Operator,
    MakerChecker,
    HumanApproval,
    Quorum,
    LegalAuthority,
    RegulatoryAuthority,
}

/// <summary>
/// Separates what KoreNet believes from what an external party has actually confirmed. An
/// internal assertion must never be reported at a higher tier than its evidence supports.
/// </summary>
public enum KrptBoundary
{
    InternalTruth,
    ExternalUnverifiedClaim,
    ExternalVerifiedFact,
    ProposedAction,
    AuthorizedAction,
    ExecutedAction,
    ReconciledAction,
}

public enum KrptSeverity
{
    Info,
    Low,
    Medium,
    High,
    Critical,
}

public enum KrptOutcome
{
    Pending,
    Succeeded,
    Failed,
    Rejected,
    Compensated,
    TimedOut,
}

public enum KrptReconciliationStatus
{
    NotReconciled,
    InProgress,
    Matched,
    Mismatched,
    Exception,
    Resolved,
}

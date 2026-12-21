namespace KoreNet.OmegaEngine.Cascades;

/// <summary>§13 — the sixteen cascade families.</summary>
public enum CascadeFamily
{
    Evidence,
    Ledger,
    Liquidity,
    Settlement,
    Contract,
    Compliance,
    Governance,
    Recovery,
    Identity,
    Reconciliation,
    Jubilee,
    Harmonic,
    Risk,
    Collateral,
    Treasury,
    SovereignFederation,
}

/// <summary>A verified event submitted to a cascade. Idempotent by EventId.</summary>
public sealed record CascadeEvent(
    string EventId,
    string? CausationId,
    string CorrelationId,
    CascadeFamily Family,
    string PayloadRef,
    IReadOnlyList<string> EvidenceRefs,
    DateTimeOffset OccurredAt);

/// <summary>A stage inside a cascade definition.</summary>
public sealed record CascadeStage(
    string StageId,
    string Name,
    int Order,
    IReadOnlyList<string> DependsOn,
    bool RequiresApproval = false);

/// <summary>
/// A cascade definition: a family plus its stages. <paramref name="Triggers"/>
/// lists other families a verified completion may trigger — the
/// cascade-of-cascades graph (§14) and must be acyclic.
/// </summary>
public sealed record CascadeDefinition(
    CascadeFamily Family,
    IReadOnlyList<CascadeStage> Stages,
    IReadOnlyList<CascadeFamily> Triggers);

public enum StageState { Pending, Running, Succeeded, Failed, DeadLettered, Skipped, Compensated, AwaitingApproval }

/// <summary>What a stage handler returns after executing.</summary>
public sealed record StageOutcome(
    bool Success,
    string? Detail = null,
    string? AssertedFinality = null);

public enum RunStatus { Running, Completed, Failed, Compensated, AwaitingApproval }

public sealed record StageRecord(
    string StageId,
    StageState State,
    int Attempts,
    string? Detail);

public sealed record CascadeRun(
    string RunId,
    string EventId,
    CascadeFamily Family,
    RunStatus Status,
    IReadOnlyList<StageRecord> Stages);

public sealed record CascadeAuditEntry(
    string EventId,
    string StageId,
    string Action,
    string Detail,
    DateTimeOffset At);

/// <summary>
/// Executes one stage. Implementations must be idempotent: the same event may
/// be replayed and must not double-execute financial effects.
/// </summary>
public interface ICascadeStageHandler
{
    Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct);

    /// <summary>Reverse a previously succeeded stage. Called in reverse order on failure.</summary>
    Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct);
}

/// <summary>
/// Durable side of the engine. The in-memory implementation below exists for
/// tests and local wiring; production persistence is MSSQL behind the same
/// contract — the engine does not care which store it holds.
/// </summary>
public interface ICascadeStore
{
    /// <summary>Records the event once. Returns false if already seen (dedup).</summary>
    Task<bool> TryRecordEventAsync(string eventId);

    Task AppendAuditAsync(CascadeAuditEntry entry);
    Task DeadLetterAsync(CascadeEvent evt, CascadeStage stage, string reason);
    Task SaveRunAsync(CascadeRun run);
    Task<CascadeRun?> GetRunAsync(string eventId);
    Task<IReadOnlyList<CascadeAuditEntry>> AuditTrailAsync(string eventId);
    Task<IReadOnlyList<(CascadeEvent Event, CascadeStage Stage, string Reason)>> DeadLettersAsync();
}

/// <summary>In-memory store for the engine core and tests.</summary>
public sealed class InMemoryCascadeStore : ICascadeStore
{
    private readonly HashSet<string> _events = new(StringComparer.Ordinal);
    private readonly List<CascadeAuditEntry> _audit = [];
    private readonly List<(CascadeEvent, CascadeStage, string)> _deadLetters = [];
    private readonly Dictionary<string, CascadeRun> _runs = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public Task<bool> TryRecordEventAsync(string eventId)
    {
        lock (_gate) return Task.FromResult(_events.Add(eventId));
    }

    public Task AppendAuditAsync(CascadeAuditEntry entry)
    {
        lock (_gate) _audit.Add(entry);
        return Task.CompletedTask;
    }

    public Task DeadLetterAsync(CascadeEvent evt, CascadeStage stage, string reason)
    {
        lock (_gate) _deadLetters.Add((evt, stage, reason));
        return Task.CompletedTask;
    }

    public Task SaveRunAsync(CascadeRun run)
    {
        lock (_gate) _runs[run.EventId] = run;
        return Task.CompletedTask;
    }

    public Task<CascadeRun?> GetRunAsync(string eventId)
    {
        lock (_gate) return Task.FromResult(_runs.TryGetValue(eventId, out var r) ? r : null);
    }

    public Task<IReadOnlyList<CascadeAuditEntry>> AuditTrailAsync(string eventId)
    {
        lock (_gate) return Task.FromResult<IReadOnlyList<CascadeAuditEntry>>(
            _audit.Where(a => a.EventId == eventId).ToList());
    }

    public Task<IReadOnlyList<(CascadeEvent, CascadeStage, string)>> DeadLettersAsync()
    {
        lock (_gate) return Task.FromResult<IReadOnlyList<(CascadeEvent, CascadeStage, string)>>(_deadLetters.ToList());
    }
}

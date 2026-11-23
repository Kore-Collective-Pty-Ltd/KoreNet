namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// §13–14 cascade engine core. Deterministic semantics:
///
/// - Idempotency: an EventId is processed once; replay returns the stored run.
/// - Causal ordering: stages run in dependency order (topological); independent
///   stages execute in parallel.
/// - Retries: a failed stage is retried up to MaxAttempts, then dead-lettered.
/// - Compensation: on failure, succeeded stages are compensated in reverse order.
/// - Human approval gates: a stage marked RequiresApproval halts the run at
///   AwaitingApproval until <see cref="ApproveAsync"/> resumes it.
/// - Cascade-of-cascades (§14): family trigger graphs are validated acyclic —
///   circular dependencies and unbounded recursion are rejected up front.
/// - Unsupported finality propagation is refused: a stage may not assert a
///   finality the event's evidence does not carry.
/// </summary>
public sealed class CascadeEngine
{
    private const int DefaultMaxAttempts = 3;

    private readonly ICascadeStore _store;
    private readonly ICascadeStageHandler _handler;

    private readonly Dictionary<string, TaskCompletionSource> _approvalGates = new(StringComparer.Ordinal);
    private readonly object _gateLock = new();

    public CascadeEngine(ICascadeStore store, ICascadeStageHandler handler)
    {
        _store = store;
        _handler = handler;
    }

    /// <summary>
    /// A stage outcome asserting settlement finality is accepted only when the
    /// event carries the corresponding external evidence (§14: no unsupported
    /// finality propagation).
    /// </summary>
    private static bool FinalitySupported(string? assertedFinality, CascadeEvent evt) =>
        assertedFinality is null
        || evt.EvidenceRefs.Contains(assertedFinality, StringComparer.Ordinal);

    /// <summary>§14 — a trigger graph containing a cycle is rejected, never executed.</summary>
    public static IReadOnlyList<string> FindCycles(IReadOnlyList<CascadeDefinition> definitions)
    {
        var edges = definitions.ToDictionary(d => d.Family, d => d.Triggers);
        var cycles = new List<string>();
        var visiting = new HashSet<CascadeFamily>();
        var visited = new HashSet<CascadeFamily>();
        var stack = new Stack<CascadeFamily>();

        void Dfs(CascadeFamily node)
        {
            if (visited.Contains(node)) return;
            if (visiting.Contains(node))
            {
                cycles.Add(string.Join("->", stack.Reverse().Append(node).Select(f => f.ToString())));
                return;
            }
            visiting.Add(node);
            stack.Push(node);
            foreach (var next in edges.TryGetValue(node, out var t) ? t : [])
                Dfs(next);
            stack.Pop();
            visiting.Remove(node);
            visited.Add(node);
        }

        foreach (var d in definitions) Dfs(d.Family);
        return cycles;
    }

    public async Task<CascadeRun> ExecuteAsync(
        CascadeDefinition definition,
        CascadeEvent evt,
        int maxAttempts = DefaultMaxAttempts,
        CancellationToken ct = default)
    {
        if (evt.Family != definition.Family)
            throw new InvalidOperationException(
                $"event family {evt.Family} does not match cascade {definition.Family}");

        // Idempotent delivery: a duplicate submission returns the existing run.
        if (!await _store.TryRecordEventAsync(evt.EventId))
        {
            var existing = await _store.GetRunAsync(evt.EventId);
            if (existing is not null) return existing;
        }

        var states = definition.Stages.ToDictionary(
            s => s.StageId, s => new StageRecord(s.StageId, StageState.Pending, 0, null),
            StringComparer.Ordinal);
        ValidateStageGraph(definition, states);

        var run = new CascadeRun(
            $"run-{evt.EventId}", evt.EventId, definition.Family,
            RunStatus.Running, states.Values.ToList());

        await Audit(evt, "engine", "run_started", $"cascade {definition.Family}");
        var failed = false;

        while (!failed)
        {
            var ready = definition.Stages.Where(s =>
            {
                var rec = states[s.StageId];
                return rec.State == StageState.Pending
                       && s.DependsOn.All(d => states[d].State == StageState.Succeeded);
            }).ToList();

            if (ready.Count == 0) break;

            if (ready.Any(s => s.RequiresApproval))
            {
                foreach (var s in ready.Where(s => s.RequiresApproval))
                    states[s.StageId] = states[s.StageId] with { State = StageState.AwaitingApproval };
                run = run with { Status = RunStatus.AwaitingApproval, Stages = Snapshot(states) };
                await _store.SaveRunAsync(run);
                await Audit(evt, "engine", "awaiting_approval",
                    string.Join(",", ready.Where(s => s.RequiresApproval).Select(s => s.StageId)));
                await WaitForApprovalAsync(evt.EventId, ct);
                foreach (var s in ready.Where(s => states[s.StageId].State == StageState.AwaitingApproval))
                    states[s.StageId] = states[s.StageId] with { State = StageState.Pending };
            }

            var results = await Task.WhenAll(ready.Select(s => RunStageAsync(s, evt, states, maxAttempts, ct)));

            if (results.Any(r => !r))
            {
                failed = true;
                foreach (var s in definition.Stages.Where(s => states[s.StageId].State == StageState.Pending))
                    states[s.StageId] = states[s.StageId] with { State = StageState.Skipped };
            }
        }

        if (failed)
        {
            await CompensateAsync(definition, evt, states, ct);
            run = run with { Status = RunStatus.Compensated, Stages = Snapshot(states) };
        }
        else
        {
            run = run with { Status = RunStatus.Completed, Stages = Snapshot(states) };
        }

        await _store.SaveRunAsync(run);
        await Audit(evt, "engine", "run_finished", run.Status.ToString());
        return run;
    }

    /// <summary>Resumes a run halted at an approval gate.</summary>
    public void Approve(string eventId)
    {
        lock (_gateLock)
            if (_approvalGates.TryGetValue(eventId, out var tcs))
                tcs.TrySetResult();
    }

    private async Task<bool> RunStageAsync(
        CascadeStage stage,
        CascadeEvent evt,
        Dictionary<string, StageRecord> states,
        int maxAttempts,
        CancellationToken ct)
    {
        for (var attempt = 1; attempt <= maxAttempts; attempt++)
        {
            states[stage.StageId] = states[stage.StageId] with { State = StageState.Running, Attempts = attempt };
            try
            {
                var outcome = await _handler.ExecuteAsync(stage, evt, ct);
                if (outcome.Success)
                {
                    if (!FinalitySupported(outcome.AssertedFinality, evt))
                    {
                        var reason = $"unsupported finality assertion '{outcome.AssertedFinality}' — no matching event evidence";
                        await Audit(evt, stage.StageId, "finality_rejected", reason);
                        await _store.DeadLetterAsync(evt, stage, reason);
                        states[stage.StageId] = states[stage.StageId] with { State = StageState.DeadLettered, Detail = reason };
                        return false;
                    }
                    states[stage.StageId] = states[stage.StageId] with { State = StageState.Succeeded, Detail = outcome.Detail };
                    await Audit(evt, stage.StageId, "stage_succeeded", outcome.Detail ?? "");
                    return true;
                }
                await Audit(evt, stage.StageId, "stage_retry", $"attempt {attempt}: {outcome.Detail}");
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                await Audit(evt, stage.StageId, "stage_error", $"attempt {attempt}: {ex.Message}");
            }
        }

        var failReason = $"stage failed after {maxAttempts} attempts";
        await _store.DeadLetterAsync(evt, stage, failReason);
        states[stage.StageId] = states[stage.StageId] with { State = StageState.DeadLettered, Detail = failReason };
        return false;
    }

    private async Task CompensateAsync(
        CascadeDefinition definition,
        CascadeEvent evt,
        Dictionary<string, StageRecord> states,
        CancellationToken ct)
    {
        foreach (var stage in definition.Stages
                     .Where(s => states[s.StageId].State == StageState.Succeeded)
                     .OrderByDescending(s => s.Order))
        {
            try
            {
                await _handler.CompensateAsync(stage, evt, ct);
                states[stage.StageId] = states[stage.StageId] with { State = StageState.Compensated };
                await Audit(evt, stage.StageId, "stage_compensated", "");
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                await Audit(evt, stage.StageId, "compensation_failed", ex.Message);
            }
        }
    }

    private async Task WaitForApprovalAsync(string eventId, CancellationToken ct)
    {
        TaskCompletionSource tcs;
        lock (_gateLock)
        {
            if (!_approvalGates.TryGetValue(eventId, out tcs!))
            {
                tcs = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
                _approvalGates[eventId] = tcs;
            }
        }
        await tcs.Task.WaitAsync(ct);
        lock (_gateLock) _approvalGates.Remove(eventId);
    }

    private static void ValidateStageGraph(CascadeDefinition def, Dictionary<string, StageRecord> states)
    {
        foreach (var s in def.Stages)
            foreach (var d in s.DependsOn)
                if (!states.ContainsKey(d))
                    throw new InvalidOperationException(
                        $"stage {s.StageId} depends on unknown stage {d}");

        // A stage graph must be acyclic; DFS would deadlock on a cycle, so reject early.
        var perm = new HashSet<string>(StringComparer.Ordinal);
        var temp = new HashSet<string>(StringComparer.Ordinal);
        void Visit(string id)
        {
            if (perm.Contains(id)) return;
            if (!temp.Add(id))
                throw new InvalidOperationException($"cyclic stage dependency at {id}");
            foreach (var d in def.Stages.First(s => s.StageId == id).DependsOn) Visit(d);
            temp.Remove(id);
            perm.Add(id);
        }
        foreach (var s in def.Stages) Visit(s.StageId);
    }

    private static List<StageRecord> Snapshot(Dictionary<string, StageRecord> states) =>
        states.Values.OrderBy(s => s.StageId, StringComparer.Ordinal).ToList();

    private Task Audit(CascadeEvent evt, string stageId, string action, string detail) =>
        _store.AppendAuditAsync(new CascadeAuditEntry(evt.EventId, stageId, action, detail, DateTimeOffset.UtcNow));
}

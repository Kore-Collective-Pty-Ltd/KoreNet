namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Cascade Engine — ordered cascade families with halt-on-failure semantics.
/// </summary>
/// <remarks>
/// A cascade is an ordered chain of stages; each stage runs only if every
/// stage before it succeeded — a failed or skipped stage halts the cascade at
/// that point and reports exactly where it stopped. Cascades compose: a
/// cascade-of-cascades runs member cascades under the same rule. Nothing
/// downstream of a failure may execute, which is what makes a cascade a
/// control surface rather than a queue.
/// </remarks>
public sealed class CascadeEngine
{
    public enum StageOutcome { Succeeded, Failed, Skipped }

    public sealed record CascadeStage(string Name, Func<CancellationToken, Task<bool>> Action);
    public sealed record StageResult(string Name, StageOutcome Outcome, string? Detail);
    public sealed record CascadeResult(
        string CascadeName,
        IReadOnlyList<StageResult> Stages,
        bool Completed,
        int FirstFailureIndex);

    /// <summary>Run a cascade. Halts at the first failed stage.</summary>
    public async Task<CascadeResult> RunAsync(
        string name, IReadOnlyList<CascadeStage> stages, CancellationToken ct = default)
    {
        var results = new List<StageResult>();
        var failedAt = -1;

        for (var i = 0; i < stages.Count; i++)
        {
            if (failedAt >= 0)
            {
                results.Add(new(stages[i].Name, StageOutcome.Skipped, "upstream stage failed"));
                continue;
            }

            bool ok;
            string? detail = null;
            try
            {
                ok = await stages[i].Action(ct);
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                ok = false;
                detail = ex.Message;
            }

            if (!ok)
            {
                failedAt = i;
                results.Add(new(stages[i].Name, StageOutcome.Failed, detail ?? "stage returned false"));
            }
            else
            {
                results.Add(new(stages[i].Name, StageOutcome.Succeeded, null));
            }
        }

        return new CascadeResult(name, results, failedAt < 0, failedAt);
    }

    /// <summary>Cascade-of-cascades: member results become the stages.</summary>
    public async Task<CascadeResult> RunCascadeOfCascadesAsync(
        string name, IReadOnlyList<(string Member, IReadOnlyList<CascadeStage> Stages)> members,
        CancellationToken ct = default)
    {
        var memberResults = new List<(string Member, CascadeResult Result)>();
        var stages = members.Select<(string, IReadOnlyList<CascadeStage>), CascadeStage>(m =>
            new(m.Item1, async c =>
            {
                var r = await RunAsync(m.Item1, m.Item2, c);
                memberResults.Add((m.Item1, r));
                return r.Completed;
            })).ToList();

        var outer = await RunAsync(name, stages, ct);
        return new CascadeResult(name, outer.Stages, outer.Completed, outer.FirstFailureIndex);
    }
}

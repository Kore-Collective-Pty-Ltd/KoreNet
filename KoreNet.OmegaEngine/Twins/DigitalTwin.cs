namespace KoreNet.OmegaEngine.Twins;

/// <summary>
/// §30 financial digital twin. A twin is a frozen copy of authoritative
/// positions at a point in time — it can be stressed, projected and compared,
/// but it is structurally incapable of writing back: there is no code path
/// from a twin to the source data. Every projection is stamped
/// <see cref="TwinProjection.IsAuthoritative"/> = false.
/// </summary>
public sealed record TwinSnapshot(
    string SnapshotId,
    DateTimeOffset AsOf,
    IReadOnlyDictionary<string, decimal> Positions);

/// <summary>A hypothetical step applied to the twin only.</summary>
public sealed record ScenarioStep(
    string Action,          // "transfer" | "adjust"
    string PositionId,
    decimal Amount,
    string? CounterpartyId = null);

public sealed record Scenario(string Name, IReadOnlyList<ScenarioStep> Steps);

public sealed record TwinProjection(
    string ScenarioName,
    IReadOnlyDictionary<string, decimal> Positions,
    IReadOnlyList<string> Deltas,
    IReadOnlyList<string> Breaches,
    bool IsAuthoritative);

public sealed record StressReport(
    IReadOnlyDictionary<string, decimal> WorstCasePositions,
    IReadOnlyList<string> Breaches,
    int ScenariosRun);

public sealed class DigitalTwin
{
    private readonly TwinSnapshot _snapshot;
    private readonly decimal _floor;

    /// <param name="floor">minimum acceptable position; balances at or below it are breaches (default 0).</param>
    public DigitalTwin(TwinSnapshot snapshot, decimal floor = 0m)
    {
        // Defensive copy — the twin must never alias authoritative state.
        _snapshot = snapshot with
        {
            Positions = new Dictionary<string, decimal>(snapshot.Positions, StringComparer.Ordinal),
        };
        _floor = floor;
    }

    /// <summary>
    /// Runs a scenario over the twin and returns the projected state. The
    /// snapshot is never mutated; the projection is the only output.
    /// </summary>
    public TwinProjection Project(Scenario scenario)
    {
        var positions = new Dictionary<string, decimal>(_snapshot.Positions, StringComparer.Ordinal);
        var deltas = new List<string>();
        var breaches = new List<string>();

        foreach (var step in scenario.Steps)
        {
            switch (step.Action)
            {
                case "transfer":
                {
                    var from = positions.GetValueOrDefault(step.PositionId);
                    var to = positions.GetValueOrDefault(step.CounterpartyId ?? "");
                    positions[step.PositionId] = from - step.Amount;
                    if (step.CounterpartyId is not null)
                        positions[step.CounterpartyId] = to + step.Amount;
                    deltas.Add($"{step.PositionId}->{step.CounterpartyId}:{step.Amount}");
                    break;
                }
                case "adjust":
                {
                    positions[step.PositionId] = positions.GetValueOrDefault(step.PositionId) + step.Amount;
                    deltas.Add($"{step.PositionId}:{(step.Amount >= 0 ? "+" : "")}{step.Amount}");
                    break;
                }
                default:
                    breaches.Add($"unknown action '{step.Action}' — step ignored");
                    break;
            }
        }

        foreach (var (id, balance) in positions)
            if (balance <= _floor)
                breaches.Add($"{id} breaches floor {_floor}: {balance}");

        return new TwinProjection(scenario.Name, positions, deltas, breaches, IsAuthoritative: false);
    }

    /// <summary>Stress testing: worst-case position per account across all scenarios.</summary>
    public StressReport Stress(IReadOnlyList<Scenario> scenarios)
    {
        var worst = new Dictionary<string, decimal>(_snapshot.Positions, StringComparer.Ordinal);
        var breaches = new List<string>();

        foreach (var s in scenarios)
        {
            var p = Project(s);
            foreach (var (id, bal) in p.Positions)
                if (!worst.TryGetValue(id, out var w) || bal < w) worst[id] = bal;
            breaches.AddRange(p.Breaches);
        }

        return new StressReport(worst, breaches, scenarios.Count);
    }
}

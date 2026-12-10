namespace KoreNet.OmegaEngine.Twins;

/// <summary>
/// §30 scenario template. Unlike a concrete <see cref="Scenario"/>, a template
/// expresses each step as a signed fraction of the position's snapshot
/// balance so the same library entry is meaningful across snapshots of
/// different scale. A template is never executed directly — it is
/// materialised into a concrete <see cref="Scenario"/> against a specific
/// <see cref="TwinSnapshot"/> first, and the materialised steps are returned
/// alongside the projection so the reviewer sees exactly what was run.
/// </summary>
/// <remarks>
/// The wildcard position id <c>"*"</c> expands to one step per position the
/// snapshot actually carries (ordinal order) — the shock applies only to
/// positions that exist, never to fabricated ones.
/// </remarks>
public sealed record ScenarioTemplateStep(
    string Action,               // "transfer" | "adjust"
    string PositionId,           // a position key, or "*" for every snapshot position
    decimal RelativeAmount,      // signed fraction of the position's snapshot balance
    string? CounterpartyId = null);

public sealed record ScenarioTemplate(
    string Name,
    string Description,
    IReadOnlyList<ScenarioTemplateStep> Steps);

/// <summary>
/// §30 twin domain definition: a named class of financial state the engine
/// can twin — which position keys the domain is expected to carry (advisory,
/// used only for coverage reporting), the breach floor applied to
/// projections, and the domain's scenario library.
/// </summary>
public sealed record TwinDomainDefinition(
    string DomainId,
    string DisplayName,
    string Description,
    decimal Floor,
    IReadOnlyList<string> PositionKeys,
    IReadOnlyList<ScenarioTemplate> ScenarioLibrary);

/// <summary>The four §30 twin domains: ledger, institution, vault, corridor.</summary>
public static class TwinDomains
{
    public const string Ledger = "ledger";
    public const string Institution = "institution";
    public const string Vault = "vault";
    public const string Corridor = "corridor";

    public static IReadOnlyList<TwinDomainDefinition> All() =>
    [
        new TwinDomainDefinition(
            Ledger,
            "Settlement Ledger Twin",
            "Twin of settlement-ledger positions — nostro/vostro balances and " +
            "suspense queues — for projection of settlement flow shocks.",
            Floor: 0m,
            PositionKeys:
            [
                "nostro-usd", "nostro-eur", "nostro-zar",
                "suspense-inbound", "suspense-outbound",
            ],
            ScenarioLibrary:
            [
                new ScenarioTemplate(
                    "nostro-usd-drawdown-30",
                    "Draw the USD nostro down by 30% of its snapshot balance, " +
                    "crediting the EUR nostro (rebalancing outflow).",
                    [new ScenarioTemplateStep("transfer", "nostro-usd", 0.30m, "nostro-eur")]),
                new ScenarioTemplate(
                    "uniform-ledger-shock-10",
                    "A uniform 10% balance reduction across every ledger position.",
                    [new ScenarioTemplateStep("adjust", "*", -0.10m)]),
                new ScenarioTemplate(
                    "suspense-backlog-clearance",
                    "Drain the outbound suspense queue entirely into the USD nostro " +
                    "(full backlog settlement).",
                    [new ScenarioTemplateStep("transfer", "suspense-outbound", 1.0m, "nostro-usd")]),
            ]),

        new TwinDomainDefinition(
            Institution,
            "Institution Exposure Twin",
            "Twin of net per-institution exposure — for counterparty-default " +
            "and concentration shocks.",
            Floor: 0m,
            PositionKeys: [], // per-institution keys are deployment-specific ("inst-<bankId>")
            ScenarioLibrary:
            [
                new ScenarioTemplate(
                    "uniform-exposure-shock-15",
                    "A 15% exposure reduction across every institution position " +
                    "(broad counterparty deterioration).",
                    [new ScenarioTemplateStep("adjust", "*", -0.15m)]),
                new ScenarioTemplate(
                    "single-institution-default",
                    "Full default of the named institution — materialises to zero " +
                    "effect when the position id is absent from the snapshot.",
                    [new ScenarioTemplateStep("adjust", "inst-primary", -1.0m)]),
            ]),

        new TwinDomainDefinition(
            Vault,
            "Vault Custody Twin",
            "Twin of vault custody balances — for drawdown, encumbrance and " +
            "reserve-adequacy shocks.",
            Floor: 0m,
            PositionKeys:
            [
                "vault-usd", "vault-eur", "vault-zar", "vault-btc",
            ],
            ScenarioLibrary:
            [
                new ScenarioTemplate(
                    "vault-usd-drawdown-15",
                    "A 15% drawdown of the USD vault (reserve call).",
                    [new ScenarioTemplateStep("adjust", "vault-usd", -0.15m)]),
                new ScenarioTemplate(
                    "cross-vault-stress-10",
                    "A uniform 10% reduction across every vault position.",
                    [new ScenarioTemplateStep("adjust", "*", -0.10m)]),
            ]),

        new TwinDomainDefinition(
            Corridor,
            "Corridor Liquidity Twin",
            "Twin of per-corridor liquidity pools — for corridor outage and " +
            "liquidity-drain shocks.",
            Floor: 0m,
            PositionKeys:
            [
                "corridor-zar-usd", "corridor-usd-eur", "corridor-zar-bwp",
            ],
            ScenarioLibrary:
            [
                new ScenarioTemplate(
                    "corridor-outage-zar-usd",
                    "Total drain of the ZAR→USD corridor pool (corridor outage).",
                    [new ScenarioTemplateStep("adjust", "corridor-zar-usd", -1.0m)]),
                new ScenarioTemplate(
                    "corridor-wide-shock-30",
                    "A 30% liquidity reduction across every corridor pool.",
                    [new ScenarioTemplateStep("adjust", "*", -0.30m)]),
            ]),
    ];
}

/// <summary>
/// Ordinal registry of <see cref="TwinDomainDefinition"/>s. Unknown domains
/// resolve to null — callers fail closed (404 / error), never fall back to
/// a default domain.
/// </summary>
public sealed class TwinDomainRegistry
{
    private readonly IReadOnlyDictionary<string, TwinDomainDefinition> _byId;

    public TwinDomainRegistry(IEnumerable<TwinDomainDefinition> definitions)
    {
        var byId = new Dictionary<string, TwinDomainDefinition>(StringComparer.OrdinalIgnoreCase);
        foreach (var def in definitions)
        {
            if (string.IsNullOrWhiteSpace(def.DomainId))
                throw new InvalidOperationException("twin domain definition with blank domainId");
            if (!byId.TryAdd(def.DomainId, def))
                throw new InvalidOperationException($"duplicate twin domain '{def.DomainId}'");
        }
        _byId = byId;
    }

    public IReadOnlyCollection<TwinDomainDefinition> All => _byId.Values.ToList();

    public TwinDomainDefinition? Get(string? domainId) =>
        !string.IsNullOrWhiteSpace(domainId) && _byId.TryGetValue(domainId, out var def)
            ? def
            : null;
}

/// <summary>
/// Materialises <see cref="ScenarioTemplate"/>s into concrete
/// <see cref="Scenario"/>s against a snapshot. The materialised scenario —
/// absolute amounts only — is what the twin runs and what callers see.
/// </summary>
public static class TwinScenarioMaterialiser
{
    /// <summary>
    /// Expand a template against <paramref name="snapshot"/>: the wildcard
    /// position id expands to every position the snapshot carries (ordinal
    /// order), and each relative amount becomes
    /// <c>snapshot balance × RelativeAmount</c>. A step naming a position the
    /// snapshot does not carry materialises against a zero balance — a no-op,
    /// never a fabricated balance.
    /// </summary>
    public static Scenario Materialise(ScenarioTemplate template, TwinSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(template);
        ArgumentNullException.ThrowIfNull(snapshot);

        var steps = new List<ScenarioStep>();
        foreach (var step in template.Steps)
        {
            var targets = step.PositionId == "*"
                ? snapshot.Positions.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList()
                : [step.PositionId];

            foreach (var target in targets)
            {
                var balance = snapshot.Positions.GetValueOrDefault(target);
                steps.Add(new ScenarioStep(
                    step.Action, target, balance * step.RelativeAmount, step.CounterpartyId));
            }
        }

        return new Scenario(template.Name, steps);
    }
}

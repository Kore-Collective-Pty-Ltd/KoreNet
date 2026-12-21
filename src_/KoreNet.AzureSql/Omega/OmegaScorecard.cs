using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Weighted certification quality score (directive §10).
/// </summary>
/// <remarks>
/// The score is informational: it reports how much of the evaluated control
/// surface is evidenced as passing. It can never produce a certification —
/// a capability reaches CERTIFIED_PRODUCTION only through the eight gates, so a
/// high score over a failed mandatory gate changes nothing about the outcome.
/// </remarks>
public sealed class OmegaScorecard
{
    /// <summary>Default weights from the directive, used when the OMEGA set has no rows.</summary>
    public static readonly IReadOnlyDictionary<string, (decimal Weight, string[] Dimensions)>
        Defaults = new Dictionary<string, (decimal, string[])>
        {
            ["IMPLEMENTATION"] = (0.15m, [OmegaDimension.ImplementationCompleteness, OmegaDimension.SourceCodeIntegrity]),
            ["INTEGRATION"] = (0.15m, [OmegaDimension.ApiIntegration, OmegaDimension.EventIntegration, OmegaDimension.DatabaseIntegrity, OmegaDimension.IntegrationTesting]),
            ["SECURITY"] = (0.15m, [OmegaDimension.SecurityCompliance, OmegaDimension.IdentityAndAuthority]),
            ["FUNCTIONAL"] = (0.15m, [OmegaDimension.FunctionalTesting]),
            ["PRODUCTION_RUNTIME"] = (0.15m, [OmegaDimension.InfrastructureReadiness, OmegaDimension.PerformanceTesting, OmegaDimension.ProductionDeployment, OmegaDimension.RuntimeVerification]),
            ["RESILIENCE"] = (0.10m, [OmegaDimension.ResilienceTesting]),
            ["OPERATIONAL_READINESS"] = (0.05m, [OmegaDimension.OperationalReadiness]),
            ["INDEPENDENT_AUDIT"] = (0.10m, [OmegaDimension.IndependentAudit]),
        };

    private readonly IReadOnlyList<(decimal Weight, IReadOnlyList<string> Dimensions)> _groups;

    public OmegaScorecard(IReadOnlyList<OmegaScorecardWeight>? rows)
    {
        if (rows is { Count: > 0 })
        {
            _groups = rows.Select(r => (
                r.Weight,
                (IReadOnlyList<string>)JsonSerializer.Deserialize<List<string>>(r.Dimensions)!))
                .ToList();
        }
        else
        {
            _groups = Defaults.Values
                .Select(v => (v.Weight, (IReadOnlyList<string>)v.Dimensions))
                .ToList();
        }
    }

    /// <summary>Quality score 0–100 across configured groups.</summary>
    public decimal Compute(IReadOnlyDictionary<string, OmegaDimensionAssessment> assessments)
    {
        decimal score = 0m;
        foreach (var (weight, dims) in _groups)
        {
            if (dims.Count == 0)
            {
                continue;
            }

            var passed = dims.Count(d =>
                assessments.TryGetValue(d, out var a)
                && a.Outcome == OmegaOutcome.Pass
                && a.EvidenceRootSha256 is not null);

            score += weight * (passed / (decimal)dims.Count) * 100m;
        }

        return Math.Round(score, 2);
    }
}

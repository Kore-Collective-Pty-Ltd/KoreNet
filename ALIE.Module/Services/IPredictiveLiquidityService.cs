using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface IPredictiveLiquidityService
{
    Task<LiquidityForecast> GenerateForecastAsync(string assetId, ForecastType type, TimeSpan horizon, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityForecast>> GetForecastsAsync(string assetId, CancellationToken ct = default);
    Task<IReadOnlyList<ScenarioSimulation>> RunScenarioSimulationAsync(string assetId, Dictionary<string, decimal> parameters, CancellationToken ct = default);
    Task<LiquidityScore> CalculateScoresAsync(string assetId, CancellationToken ct = default);
    Task<SystemLiquidityIndex> CalculateSystemIndexAsync(CancellationToken ct = default);
}

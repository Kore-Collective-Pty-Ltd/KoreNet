using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface ILiquidityStrategyService
{
    Task<LiquidityStrategy> CreateStrategyAsync(LiquidityStrategy strategy, CancellationToken ct = default);
    Task<LiquidityStrategy> ActivateStrategyAsync(string strategyId, CancellationToken ct = default);
    Task<LiquidityStrategy> DeactivateStrategyAsync(string strategyId, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityStrategy>> GetActiveStrategiesAsync(CancellationToken ct = default);
    Task<IReadOnlyList<StrategyTestResult>> TestStrategyAsync(string strategyId, Dictionary<string, decimal> scenarioParams, CancellationToken ct = default);
    Task<LiquidityStrategy?> GetStrategyByIdAsync(string strategyId, CancellationToken ct = default);
}

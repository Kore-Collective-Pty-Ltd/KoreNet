using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface ILiquidityOptimizationService
{
    Task<OptimizationResult> OptimizeRoutingAsync(string assetId, decimal amount, OptimizationTarget target, CancellationToken ct = default);
    Task<OptimizationResult> OptimizeSettlementAsync(string transferId, CancellationToken ct = default);
    Task<OptimizationResult> OptimizeCollateralUsageAsync(string assetId, CancellationToken ct = default);
    Task<OptimizationResult> OptimizeLiquidityAllocationAsync(IEnumerable<string> assetIds, CancellationToken ct = default);
    Task<IReadOnlyList<OptimizationResult>> GetOptimizationHistoryAsync(string assetId, int limit = 50, CancellationToken ct = default);
}

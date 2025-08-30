using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.ULL
{
    public interface IULLLiquidityService
    {
        Task<decimal> ComputeQuantumLiquidityAsync(LiquiditySourceSnapshot snapshot, CancellationToken ct = default);
    }

    public interface ICrossAssetAggregationService
    {
        Task<decimal> AggregateAsync(IEnumerable<decimal> institutionOutputs, CancellationToken ct = default);
    }

    public interface IGyroRebalancer
    {
        Task<IReadOnlyList<GyroRebalanceDirective>> RebalanceAsync(IReadOnlyList<(string id, decimal rho, (decimal x, decimal y) pos)> institutions, CancellationToken ct = default);
    }

    public interface IULLRepository
    {
        Task StoreSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default);
    }

    public interface IULLScheduler
    {
        Task StartAsync(CancellationToken ct);
    }
}

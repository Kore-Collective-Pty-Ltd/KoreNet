using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IULLLiquidityEngine
    {
        Task<double> ComputeSnapshotAsync(
            IReadOnlyCollection<AssetLiquidityInput> inputs,
            double sigmaQce,
            IReadOnlyList<(double t, double gamma)> consensusSeries,
            double nowT,
            CancellationToken ct = default);
        double ComputeLiquidity(DateTime t, IEnumerable<Models.AssetLiquidityInput> inputs, double sigmaQce, Func<DateTime, double> gamma);

    }
}

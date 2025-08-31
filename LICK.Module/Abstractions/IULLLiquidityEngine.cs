using System;
using System.Collections.Generic;

namespace LICK.Module.Abstractions
{
    public interface IULLLiquidityEngine
    {
        double ComputeLiquidity(DateTime t, IEnumerable<Models.AssetLiquidityInput> inputs, double sigmaQce, Func<DateTime, double> gamma);
    }
}

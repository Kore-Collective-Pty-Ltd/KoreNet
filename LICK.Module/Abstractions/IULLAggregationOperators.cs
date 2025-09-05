using System.Collections.Generic;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IULLAggregationOperators
    {
        LiquidityPoolResult OpPlus(IReadOnlyCollection<InstitutionLiquidity> institutions, MASLParams masl);
        QceResult OpTimes(LiquidityPoolResult pooled, QceParams qce);
    }
}

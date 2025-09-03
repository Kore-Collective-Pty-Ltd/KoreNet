using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;

namespace LICK.Module.Services
{
    public class ULLAggregationOperators : IULLAggregationOperators
    {
        public LICK.Module.Models.LiquidityPoolResult OpPlus(IReadOnlyCollection<LICK.Module.Models.InstitutionLiquidity> institutions, LICK.Module.Models.MASLParams masl)
        {
            var total = institutions.Sum(i => i.Liquidity * i.CapacityWeight * masl.AlphaWeight);
            return new LICK.Module.Models.LiquidityPoolResult { Total = total, Institutions = institutions.Count };
        }

        public LICK.Module.Models.QceResult OpTimes(LICK.Module.Models.LiquidityPoolResult pooled, LICK.Module.Models.QceParams qce)
        {
            var adjusted = qce.Certified ? pooled.Total * (1.0 + qce.Sigma) : pooled.Total * qce.DegradeFactor;
            return new LICK.Module.Models.QceResult { Adjusted = adjusted, Certified = qce.Certified };
        }
    }
}

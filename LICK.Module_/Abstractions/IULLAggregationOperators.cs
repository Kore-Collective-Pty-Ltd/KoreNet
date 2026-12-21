using LICK.Module.Models;
using System.Collections.Generic;

namespace LICK.Module.Abstractions
{
    public interface IULLAggregationOperators
    {
        Models.LiquidityPoolResult MASL(IEnumerable<Models.InstitutionLiquidity> institutions, Models.MASLParams parameters);
        Models.QceResult QCECertify(Models.LiquidityPoolResult pool, Models.QceParams parameters);
        Models.LiquidityPoolResult OpPlus(IEnumerable<Models.LiquidityPoolResult> pools);
        Models.LiquidityPoolResult OpTimes(Models.LiquidityPoolResult a, Models.LiquidityPoolResult b);
        LiquidityPoolResult OpPlus(IReadOnlyCollection<InstitutionLiquidity> institutions, MASLParams masl);
        QceResult OpTimes(LiquidityPoolResult pooled, QceParams qce);
    }
}

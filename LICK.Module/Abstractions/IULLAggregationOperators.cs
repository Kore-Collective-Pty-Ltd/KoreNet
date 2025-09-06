using System.Collections.Generic;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IULLAggregationOperators
    {
        LiquidityPoolResult MASL(IEnumerable<InstitutionLiquidity> institutions, MASLParams parameters);
        QceResult QCECertify(LiquidityPoolResult pool, QceParams parameters);
        LiquidityPoolResult OpPlus(IEnumerable<LiquidityPoolResult> pools);
        LiquidityPoolResult OpTimes(LiquidityPoolResult a, LiquidityPoolResult b);
    }
}

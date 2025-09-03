<<<<<<< HEAD
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public sealed class ULLAggregationOperators : IULLAggregationOperators
    {
        public LICK.Module.Models.LiquidityPoolResult MASL(IEnumerable<LICK.Module.Models.InstitutionLiquidity> institutions, LICK.Module.Models.MASLParams parameters)
        {
            var dict = new Dictionary<string, double>();
            foreach (var inst in institutions ?? Enumerable.Empty<LICK.Module.Models.InstitutionLiquidity>())
            {
                foreach (var kv in inst.AssetLiquidity)
                {
                    var val = kv.Value;
                    if (parameters != null && parameters.Threshold > 0 && val < parameters.Threshold)
                        continue;
                    dict[kv.Key] = dict.TryGetValue(kv.Key, out var cur) ? cur + val * (parameters?.Weight ?? 1d) : val * (parameters?.Weight ?? 1d);
                }
            }
            return new LICK.Module.Models.LiquidityPoolResult(dict, "MASL");
        }

        public LICK.Module.Models.QceResult QCECertify(LICK.Module.Models.LiquidityPoolResult pool, LICK.Module.Models.QceParams parameters)
        {
            var certified = pool != null && pool.AssetLiquidity != null && pool.AssetLiquidity.Count > 0;
            var sigma = parameters?.Sigma ?? 0d;
            var scope = parameters?.Scope ?? pool?.Scope ?? "QCE";
            return new LICK.Module.Models.QceResult(certified, sigma, scope);
        }

        public LICK.Module.Models.LiquidityPoolResult OpPlus(IEnumerable<LICK.Module.Models.LiquidityPoolResult> pools)
        {
            var agg = new Dictionary<string, double>();
            foreach (var p in pools ?? Enumerable.Empty<LICK.Module.Models.LiquidityPoolResult>())
            {
                foreach (var kv in p.AssetLiquidity)
                {
                    agg[kv.Key] = agg.TryGetValue(kv.Key, out var cur) ? cur + kv.Value : kv.Value;
                }
            }
            return new LICK.Module.Models.LiquidityPoolResult(agg, "OP_PLUS");
        }

        public LICK.Module.Models.LiquidityPoolResult OpTimes(LICK.Module.Models.LiquidityPoolResult a, LICK.Module.Models.LiquidityPoolResult b)
        {
            var res = new Dictionary<string, double>();
            var keys = (a?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>()).Union(b?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>()).Distinct();
            foreach (var k in keys)
            {
                var av = (a != null && a.AssetLiquidity.TryGetValue(k, out var avv)) ? avv : 0d;
                var bv = (b != null && b.AssetLiquidity.TryGetValue(k, out var bvv)) ? bvv : 0d;
                res[k] = av * bv;
            }
            return new LICK.Module.Models.LiquidityPoolResult(res, "OP_TIMES");
        }
    }
}
||||||| merged common ancestors
=======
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
>>>>>>> origin/main

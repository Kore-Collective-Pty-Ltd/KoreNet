using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public sealed class ULLAggregationOperators : IULLAggregationOperators
    {
        public Models.LiquidityPoolResult MASL(IEnumerable<Models.InstitutionLiquidity> institutions, Models.MASLParams parameters)
        {
            var dict = new Dictionary<string, double>();
            foreach (var inst in institutions ?? Enumerable.Empty<Models.InstitutionLiquidity>())
            {
                foreach (var kv in inst.AssetLiquidity)
                {
                    var val = kv.Value;
                    if (parameters != null && parameters.Threshold > 0 && val < parameters.Threshold)
                        continue;
                    dict[kv.Key] = dict.TryGetValue(kv.Key, out var cur) ? cur + val * (parameters?.Weight ?? 1d) : val * (parameters?.Weight ?? 1d);
                }
            }
            return new Models.LiquidityPoolResult(dict, "MASL");
        }

        public Models.QceResult QCECertify(Models.LiquidityPoolResult pool, Models.QceParams parameters)
        {
            var certified = pool != null && pool.AssetLiquidity != null && pool.AssetLiquidity.Count > 0;
            var sigma = parameters?.Sigma ?? 0d;
            var scope = parameters?.Scope ?? pool?.Scope ?? "QCE";
            var adjusted = pool?.Total ?? 0d;
            if (parameters != null && parameters.DegradeFactor > 0)
                adjusted *= parameters.DegradeFactor;
            return new Models.QceResult(certified, sigma, scope, adjusted);
        }

        public Models.LiquidityPoolResult OpPlus(IEnumerable<Models.LiquidityPoolResult> pools)
        {
            var agg = new Dictionary<string, double>();
            foreach (var p in pools ?? Enumerable.Empty<Models.LiquidityPoolResult>())
            {
                foreach (var kv in p.AssetLiquidity)
                {
                    agg[kv.Key] = agg.TryGetValue(kv.Key, out var cur) ? cur + kv.Value : kv.Value;
                }
            }
            return new Models.LiquidityPoolResult(agg, "OP_PLUS");
        }

        public Models.LiquidityPoolResult OpTimes(Models.LiquidityPoolResult a, Models.LiquidityPoolResult b)
        {
            var res = new Dictionary<string, double>();
            var keys = (a?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>()).Union(b?.AssetLiquidity?.Keys ?? Enumerable.Empty<string>()).Distinct();
            foreach (var k in keys)
            {
                var av = (a != null && a.AssetLiquidity.TryGetValue(k, out var avv)) ? avv : 0d;
                var bv = (b != null && b.AssetLiquidity.TryGetValue(k, out var bvv)) ? bvv : 0d;
                res[k] = av * bv;
            }
            return new Models.LiquidityPoolResult(res, "OP_TIMES");
        }
    }
}

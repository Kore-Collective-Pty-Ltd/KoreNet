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

        public LICK.Module.Models.LiquidityPoolResult OpPlus(IReadOnlyCollection<LICK.Module.Models.InstitutionLiquidity> institutions, LICK.Module.Models.MASLParams masl)
        {
            var aggregatedAssets = new Dictionary<string, double>();
            foreach (var institution in institutions)
            {
                foreach (var asset in institution.AssetLiquidity)
                {
                    var weightedValue = asset.Value * institution.CapacityWeight * masl.AlphaWeight;
                    aggregatedAssets[asset.Key] = aggregatedAssets.TryGetValue(asset.Key, out var existing) ? existing + weightedValue : weightedValue;
                }
            }
            return new LICK.Module.Models.LiquidityPoolResult(aggregatedAssets, "OP_PLUS_INSTITUTIONS");
        }

        public LICK.Module.Models.LiquidityPoolResult OpTimes(LICK.Module.Models.LiquidityPoolResult a, LICK.Module.Models.LiquidityPoolResult b)
        {
            var combinedAssets = new Dictionary<string, double>();
            foreach (var asset in a.AssetLiquidity)
                combinedAssets[asset.Key] = asset.Value;
            foreach (var asset in b.AssetLiquidity)
                combinedAssets[asset.Key] = combinedAssets.TryGetValue(asset.Key, out var existing) ? existing * asset.Value : asset.Value;
            return new LICK.Module.Models.LiquidityPoolResult(combinedAssets, "OP_TIMES");
        }
    }
}

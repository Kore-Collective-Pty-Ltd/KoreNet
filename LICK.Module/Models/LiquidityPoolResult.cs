
using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed class LiquidityPoolResult
    {
        public IReadOnlyDictionary<string, double> AssetLiquidity { get; init; }
        public string Scope { get; init; }
        public double Total { get; set; }
        public int Institutions { get; set; }
        
        public LiquidityPoolResult(IReadOnlyDictionary<string, double> assetLiquidity, string scope)
        {
            AssetLiquidity = assetLiquidity;
            Scope = scope;
        }
    }
}

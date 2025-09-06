
using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed class LiquidityPoolResult
    {
        public IReadOnlyDictionary<string, double> AssetLiquidity { get; set; }
        public string Scope { get; set; }
        public double Total { get; set; }
        public int Institutions { get; set; }
        
        public LiquidityPoolResult() { }
        
        public LiquidityPoolResult(IReadOnlyDictionary<string, double> assetLiquidity, string scope)
        {
            AssetLiquidity = assetLiquidity;
            Scope = scope;
        }
    }
}

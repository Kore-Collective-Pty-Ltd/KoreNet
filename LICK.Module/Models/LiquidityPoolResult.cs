using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed class LiquidityPoolResult
    {
        public IReadOnlyDictionary<string, double> AssetLiquidity { get; init; }
        public string Scope { get; init; }
        public Dictionary<string, string> Metadata { get; init; }
        
        public LiquidityPoolResult(IReadOnlyDictionary<string, double> assetLiquidity, string scope)
        {
            AssetLiquidity = assetLiquidity;
            Scope = scope;
            Metadata = new Dictionary<string, string>();
        }
    }
}

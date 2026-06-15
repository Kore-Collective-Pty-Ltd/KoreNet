using System.Collections.Generic;

namespace LICK.Module.Models
{
    public class InstitutionLiquidity
    {
        public string Id { get; set; } = string.Empty;
        public Dictionary<string, double> AssetLiquidity { get; set; } = new();
        public double Liquidity { get; set; }
        public double CapacityWeight { get; set; } = 1.0;

        public InstitutionLiquidity()
        {
        }

        public InstitutionLiquidity(string id, Dictionary<string, double> assetLiquidity)
        {
            Id = id;
            AssetLiquidity = assetLiquidity;
            Liquidity = assetLiquidity.Values.Sum();
        }
    }
}

using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed record InstitutionLiquidity(string InstitutionId, IReadOnlyDictionary<string, double> AssetLiquidity)
    {
        public double Liquidity { get; set; }
        public double CapacityWeight { get; set; } = 1.0;
    }
  
    public class InstitutionLiquidity
    {
        public double Liquidity { get; set; }
        public double CapacityWeight { get; set; } = 1.0;
    }
}

using System.Collections.Generic;

namespace LICK.Module.Models
{
    public class InstitutionLiquidity
    {
        public string InstitutionId { get; set; } = "";
        public double Liquidity { get; set; }
        public double CapacityWeight { get; set; } = 1.0;
    }
}

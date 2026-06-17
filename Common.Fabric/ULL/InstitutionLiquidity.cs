using System.Collections.Generic;

namespace Common.Fabric.ULL
{
    public class InstitutionLiquidity
    {
        public string Id { get; set; } = string.Empty;
        public Dictionary<string, double> AssetLiquidity { get; set; } = new();
        public string Region { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
    }
}

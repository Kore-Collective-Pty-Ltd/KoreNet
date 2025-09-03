using System;
using System.Collections.Generic;

namespace Common.Fabric.ULL
{
    public class AssetLiquidity
    {
        public string AssetId { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public decimal Beta { get; set; }
        public decimal Lambda { get; set; }
    }

    public class LiquiditySourceSnapshot
    {
        public DateTimeOffset Timestamp { get; set; }
        public List<AssetLiquidity> Assets { get; set; } = new();
        public decimal SigmaQce { get; set; }
        public decimal GammaConsensusIntegral { get; set; }
    }

    public class ULLSnapshot
    {
        public Guid Id { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public decimal UllLiquid { get; set; }
        public decimal AggregatedLiquidity { get; set; }
    }

    public class GyroRebalanceDirective
    {
        public string I { get; set; } = string.Empty;
        public string J { get; set; } = string.Empty;
        public string K { get; set; } = string.Empty;
        public decimal DeltaLiquidity { get; set; }
    }
}

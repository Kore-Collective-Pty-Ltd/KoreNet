namespace LICK.Module.Models
{

    public class AssetLiquidityInput
    {
        public string Asset { get; set; } = "USD";
        public double AmountUsd { get; set; }
        public double Beta { get; set; }
        public double Lambda { get; set; }
    }
}

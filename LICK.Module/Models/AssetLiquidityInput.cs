namespace LICK.Module.Models
{
    public sealed record AssetLiquidityInput(string Asset, double L_t, double Beta, double Lambda)
    {
        public double AmountUsd => L_t;
    }

    public class AssetLiquidityInput
    {
        public double AmountUsd => L_t;
    }
}

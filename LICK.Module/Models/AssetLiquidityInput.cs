namespace LICK.Module.Models
{
    public sealed record AssetLiquidityInput(string Asset, double L_t, double Beta, double Lambda);
    public string Asset { get; set; } = "USD";
    public double AmountUsd { get; set; }
    public double Beta { get; set; }
    public double Lambda { get; set; }
}

}

namespace LICK.Module.Models
{
    public sealed class MASLParams
    {
        public double Threshold { get; init; }
        public double Weight { get; init; }
        public double AlphaWeight { get; set; } = 1.0;
        public string Policy { get; init; }
    }
}

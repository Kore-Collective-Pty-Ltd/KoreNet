namespace LICK.Module.Models
{
    public sealed class QceParams
    {
        public double Sigma { get; init; }
        public string Scope { get; init; }
        public bool Certified { get; set; } = true;
        public double DegradeFactor { get; set; } = 0.8;
    }
}

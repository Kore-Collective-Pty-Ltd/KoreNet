namespace LICK.Module.Models
{
    public class QceParams
    {
        public bool Certified { get; set; } = true;
        public double Sigma { get; set; } = 0.15;
        public double DegradeFactor { get; set; } = 0.8;
    }
}

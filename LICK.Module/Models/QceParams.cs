<<<<<<< HEAD
namespace LICK.Module.Models
{
    public sealed class QceParams
    {
        public double Sigma { get; init; }
        public string Scope { get; init; }
    }
}
||||||| merged common ancestors
=======
namespace LICK.Module.Models
{
    public class QceParams
    {
        public bool Certified { get; set; } = true;
        public double Sigma { get; set; } = 0.15;
        public double DegradeFactor { get; set; } = 0.8;
    }
}
>>>>>>> origin/main

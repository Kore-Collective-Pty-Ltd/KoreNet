<<<<<<< HEAD
namespace LICK.Module.Models
{
    public sealed class QceResult
    {
        public bool Certified { get; init; }
        public double SigmaApplied { get; init; }
        public string Scope { get; init; }
        public QceResult(bool certified, double sigmaApplied, string scope)
        {
            Certified = certified;
            SigmaApplied = sigmaApplied;
            Scope = scope;
        }
    }
}
||||||| merged common ancestors
=======
namespace LICK.Module.Models
{
    public class QceResult
    {
        public double Adjusted { get; set; }
        public bool Certified { get; set; }
    }
}
>>>>>>> origin/main

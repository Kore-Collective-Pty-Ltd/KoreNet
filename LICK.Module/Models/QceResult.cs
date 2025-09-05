namespace LICK.Module.Models
{
    public sealed class QceResult
    {
        public bool Certified { get; init; }
        public double SigmaApplied { get; init; }
        public string Scope { get; init; }
        public double Adjusted { get; init; }
        
        public QceResult(bool certified, double sigmaApplied, string scope, double adjusted)
        {
            Certified = certified;
            SigmaApplied = sigmaApplied;
            Scope = scope;
            Adjusted = adjusted;
        }
    }
}

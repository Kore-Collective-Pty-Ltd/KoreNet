namespace LICK.Module.Models
{
    public sealed class QceResult
    {
        public bool Certified { get; set; }
        public double SigmaApplied { get; set; }
        public string Scope { get; set; }
        public double Adjusted { get; set; }
        
        public QceResult() { }
        
        public QceResult(bool certified, double sigmaApplied, string scope, double adjusted)
        {
            Certified = certified;
            SigmaApplied = sigmaApplied;
            Scope = scope;
            Adjusted = adjusted;
        }
    }
}

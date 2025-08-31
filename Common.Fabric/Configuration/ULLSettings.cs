using System.Collections.Generic;

namespace Common.Fabric.Configuration
{
    public sealed class ULLSettings
    {
        public double DefaultSigmaQce { get; set; } = 0.1;
        public Dictionary<string, double> BaselRiskWeights { get; set; } = new Dictionary<string, double>();
        public Dictionary<string, double> DecayLambdas { get; set; } = new Dictionary<string, double>();
    }
}

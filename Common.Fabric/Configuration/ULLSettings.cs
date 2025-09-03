<<<<<<< HEAD
using System.Collections.Generic;

namespace Common.Fabric.Configuration
{
    public sealed class ULLSettings
    {
        public bool Enabled { get; set; } = true;
        public double DefaultSigmaQce { get; set; } = 0.1;
        public Dictionary<string, double> BaselRiskWeights { get; set; } = new Dictionary<string, double>();
        public Dictionary<string, double> DecayLambdas { get; set; } = new Dictionary<string, double>();
    }
}
||||||| merged common ancestors
=======
using System.Collections.Generic;

namespace Common.Fabric.Configuration
{
    public class ULLSettings
    {
        public bool Enabled { get; set; } = true;
        public double DefaultSigmaQce { get; set; } = 0.15;

        public Dictionary<string, double> BaselRiskWeights { get; set; } = new()
        {
            { "Cash", 0.0 },
            { "Sovereign", 0.2 },
            { "Bank", 0.2 },
            { "Corporate", 1.0 },
            { "Equity", 1.2 },
            { "Crypto", 1.5 }
        };

        public Dictionary<string, double> DecayLambdas { get; set; } = new()
        {
            { "Overnight", 0.8 },
            { "ShortTerm", 0.5 },
            { "LongTerm", 0.2 }
        };
    }
}
>>>>>>> origin/main

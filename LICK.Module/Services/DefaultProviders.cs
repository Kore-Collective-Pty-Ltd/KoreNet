using System;
using LICK.Module.Abstractions;

namespace LICK.Module.Services
{
    public sealed class DefaultConsensusGammaProvider : IConsensusGammaProvider
    {
        public double Gamma(DateTime t) => 1.0;
    }

    public sealed class DefaultQuantumComplianceSigmaProvider : IQuantumComplianceSigmaProvider
    {
        public double GetSigma(string scope) => 0.1;
    }
}

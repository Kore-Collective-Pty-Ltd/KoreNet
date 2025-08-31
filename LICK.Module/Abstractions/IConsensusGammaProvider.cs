using System;

namespace LICK.Module.Abstractions
{
    public interface IConsensusGammaProvider
    {
        double Gamma(DateTime t);
    }
}

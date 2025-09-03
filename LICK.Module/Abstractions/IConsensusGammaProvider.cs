<<<<<<< HEAD
using System;

namespace LICK.Module.Abstractions
{
    public interface IConsensusGammaProvider
    {
        double Gamma(DateTime t);
    }
}
||||||| merged common ancestors
=======
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace LICK.Module.Abstractions
{
    public interface IConsensusGammaProvider
    {
        Task<IReadOnlyList<(double t, double gamma)>> GetSeriesAsync(double sinceT, double untilT, CancellationToken ct = default);
        Task<double> GetRollingEstimateAsync(CancellationToken ct = default);
    }
}
>>>>>>> origin/main

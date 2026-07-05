using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using LICK.Module.Abstractions;

namespace LICK.Module.Services
{
    public class DefaultConsensusGammaProvider : IConsensusGammaProvider
    {
        public double Gamma(DateTime t) => 0.0;

        public Task<IReadOnlyList<(double t, double gamma)>> GetSeriesAsync(double sinceT, double untilT, CancellationToken ct = default)
        {
            var series = new List<(double t, double gamma)>
            {
                (sinceT, 0.0),
                (untilT, 0.0)
            };
            return Task.FromResult((IReadOnlyList<(double t, double gamma)>)series);
        }

        public Task<double> GetRollingEstimateAsync(CancellationToken ct = default) => Task.FromResult(0.0);
    }

    public sealed class DefaultQuantumComplianceSigmaProvider : IQuantumComplianceSigmaProvider
    {
        private readonly double _sigma;
        
        public DefaultQuantumComplianceSigmaProvider(double sigma = 0.15) 
        { 
            _sigma = sigma; 
        }
        
        public Task<double> GetSigmaAsync(CancellationToken ct = default) => Task.FromResult(_sigma);
        
        public double GetSigma(string scope) => _sigma;
    }
}

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public class ULLLiquidityEngine : IULLLiquidityEngine
    {
        private readonly IConsensusGammaProvider _gamma;
        private readonly IQuantumComplianceSigmaProvider _sigma;

        public ULLLiquidityEngine(IConsensusGammaProvider gamma, IQuantumComplianceSigmaProvider sigma)
        {
            _gamma = gamma;
            _sigma = sigma;
        }

        public async Task<double> ComputeSnapshotAsync(
            IReadOnlyCollection<AssetLiquidityInput> inputs,
            double sigmaQce,
            IReadOnlyList<(double t, double gamma)> consensusSeries,
            double nowT,
            CancellationToken ct = default)
        {
            var baseSum = inputs.Sum(i => i.Beta * i.AmountUsd * Math.Exp(-i.Lambda * nowT));
            double sigma = sigmaQce > 0 ? sigmaQce : await _sigma.GetSigmaAsync(ct);
            var series = consensusSeries;
            if (series == null || series.Count == 0)
            {
                var est = await _gamma.GetRollingEstimateAsync(ct);
                return baseSum + sigma * est * nowT;
            }

            double integral = 0.0;
            for (int k = 1; k < series.Count; k++)
            {
                var (t0, g0) = series[k - 1];
                var (t1, g1) = series[k];
                var dt = t1 - t0;
                if (dt > 0)
                {
                    integral += 0.5 * (g0 + g1) * dt;
                }
            }

            return baseSum + sigma * integral;
        }
    }
}

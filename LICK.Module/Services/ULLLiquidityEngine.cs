<<<<<<< HEAD
using System;
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public sealed class ULLLiquidityEngine : IULLLiquidityEngine
    {
        public double ComputeLiquidity(DateTime t, IEnumerable<AssetLiquidityInput> inputs, double sigmaQce, Func<DateTime, double> gamma)
        {
            if (inputs == null) return 0d;
            var timeSeconds = Math.Max(0d, (t - DateTime.UnixEpoch).TotalSeconds);
            double sum = 0d;
            foreach (var a in inputs)
            {
                var decay = Math.Exp(-a.Lambda * timeSeconds);
                sum += a.Beta * a.L_t * decay;
            }

            if (gamma != null)
            {
                var now = DateTime.UnixEpoch;
                var end = t;
                var steps = 64;
                if (end <= now) steps = 0;
                double integral = 0d;
                if (steps > 0)
                {
                    var dt = (end - now).TotalSeconds / steps;
                    var cur = now;
                    double prev = gamma(cur);
                    for (int i = 1; i <= steps; i++)
                    {
                        cur = now.AddSeconds(dt * i);
                        double g = gamma(cur);
                        integral += 0.5d * (prev + g) * dt;
                        prev = g;
                    }
                }
                sum += sigmaQce * integral;
            }

            return sum;
        }
    }
}
||||||| merged common ancestors
=======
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
>>>>>>> origin/main

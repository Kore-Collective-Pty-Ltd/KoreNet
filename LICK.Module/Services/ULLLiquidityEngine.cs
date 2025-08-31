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

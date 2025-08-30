using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ULL;
using Common.Fabric.Consensus;

namespace KoreNet.API.Services
{
    public class ULLLiquidityService : IULLLiquidityService
    {
        private readonly IConsensusService _consensus;

        public ULLLiquidityService(IConsensusService consensus)
        {
            _consensus = consensus;
        }

        public async Task<decimal> ComputeQuantumLiquidityAsync(LiquiditySourceSnapshot snapshot, CancellationToken ct = default)
        {
            decimal sum = 0m;
            var t = 0.1m;
            foreach (var a in snapshot.Assets)
            {
                var decay = (decimal)Math.Exp(-(double)(a.Lambda * t));
                sum += a.Beta * a.AmountUsd * decay;
            }
            var qce = await _consensus.GetQceFactorAsync(ct);
            return sum + qce;
        }
    }

    public class CrossAssetAggregationService : ICrossAssetAggregationService
    {
        public Task<decimal> AggregateAsync(IEnumerable<decimal> institutionOutputs, CancellationToken ct = default)
        {
            var val = institutionOutputs.DefaultIfEmpty(0m).Sum();
            return Task.FromResult(val);
        }
    }

    public class GyroRebalancer : IGyroRebalancer
    {
        public Task<IReadOnlyList<GyroRebalanceDirective>> RebalanceAsync(IReadOnlyList<(string id, decimal rho, (decimal x, decimal y) pos)> institutions, CancellationToken ct = default)
        {
            var directives = new List<GyroRebalanceDirective>();
            if (institutions.Count < 3) return Task.FromResult((IReadOnlyList<GyroRebalanceDirective>)directives);
            var rhoGlobal = institutions.Sum(i => i.rho);
            var sigma2 = 1m;
            for (int i = 0; i + 2 < institutions.Count; i++)
            {
                var a = institutions[i];
                var b = institutions[i + 1];
                var c = institutions[i + 2];
                var dist = Dist2(a.pos, b.pos) + Dist2(b.pos, c.pos) + Dist2(c.pos, a.pos);
                var weight = (a.rho * b.rho * c.rho) / (rhoGlobal == 0 ? 1 : rhoGlobal);
                var factor = (decimal)Math.Exp(-(double)(dist / sigma2));
                directives.Add(new GyroRebalanceDirective
                {
                    I = a.id,
                    J = b.id,
                    K = c.id,
                    DeltaLiquidity = weight * factor
                });
            }
            return Task.FromResult((IReadOnlyList<GyroRebalanceDirective>)directives);
        }

        private static decimal Dist2((decimal x, decimal y) p, (decimal x, decimal y) q)
        {
            var dx = p.x - q.x;
            var dy = p.y - q.y;
            return dx * dx + dy * dy;
        }
    }
}

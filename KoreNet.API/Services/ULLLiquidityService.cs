using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Consensus;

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
            return Task.FromResult(val); // Production: sync result wrapped
        }
    }

    public class GyroRebalancer : IGyroRebalancer
    {
        public Task<IReadOnlyList<GyroRebalanceDirective>> RebalanceAsync(IReadOnlyList<(string id, decimal rho, (decimal x, decimal y) pos)> institutions, CancellationToken ct = default)
        {
            var directives = new List<GyroRebalanceDirective>();
            if (institutions.Count < 3) return Task.FromResult((IReadOnlyList<GyroRebalanceDirective>)directives);
            
            var rhoGlobal = institutions.Sum(i => i.rho);
            var sigma = 1m;
            
            for (int i = 0; i < institutions.Count - 2; i++)
            {
                for (int j = i + 1; j < institutions.Count - 1; j++)
                {
                    for (int k = j + 1; k < institutions.Count; k++)
                    {
                        var instI = institutions[i];
                        var instJ = institutions[j];
                        var instK = institutions[k];
                        
                        var thirdDerivativeU = ComputeThirdDerivativeUtility(instI.rho, instJ.rho, instK.rho);
                        var riskRatio = (instI.rho * instJ.rho * instK.rho) / (rhoGlobal == 0 ? 1 : rhoGlobal);
                        var distanceSquared = ComputeDistanceSquared(instI.pos, instJ.pos, instK.pos);
                        var exponentialFactor = (decimal)Math.Exp(-(double)(distanceSquared / (sigma * sigma)));
                        
                        var deltaLiquidity = thirdDerivativeU * riskRatio * exponentialFactor;
                        
                        directives.Add(new GyroRebalanceDirective
                        {
                            I = instI.id,
                            J = instJ.id,
                            K = instK.id,
                            DeltaLiquidity = deltaLiquidity
                        });
                    }
                }
            }
            
            return Task.FromResult((IReadOnlyList<GyroRebalanceDirective>)directives);
        }

        private static decimal ComputeThirdDerivativeUtility(decimal rhoI, decimal rhoJ, decimal rhoK)
        {
            var deltaR = 0.001m;
            var baseUtility = ComputeUtility(rhoI, rhoJ, rhoK);
            var perturbedUtility = ComputeUtility(rhoI + deltaR, rhoJ + deltaR, rhoK + deltaR);
            return (perturbedUtility - baseUtility) / (deltaR * deltaR * deltaR);
        }

        private static decimal ComputeUtility(decimal rhoI, decimal rhoJ, decimal rhoK)
        {
            return (decimal)(Math.Log((double)(1 + rhoI)) + Math.Log((double)(1 + rhoJ)) + Math.Log((double)(1 + rhoK))) 
                   - 0.5m * (rhoI * rhoI + rhoJ * rhoJ + rhoK * rhoK);
        }

        private static decimal ComputeDistanceSquared((decimal x, decimal y) posI, (decimal x, decimal y) posJ, (decimal x, decimal y) posK)
        {
            var distIJ = (posI.x - posJ.x) * (posI.x - posJ.x) + (posI.y - posJ.y) * (posI.y - posJ.y);
            var distJK = (posJ.x - posK.x) * (posJ.x - posK.x) + (posJ.y - posK.y) * (posJ.y - posK.y);
            var distKI = (posK.x - posI.x) * (posK.x - posI.x) + (posK.y - posI.y) * (posK.y - posI.y);
            return distIJ + distJK + distKI;
        }

        private static decimal Dist2((decimal x, decimal y) p, (decimal x, decimal y) q)
        {
            var dx = p.x - q.x;
            var dy = p.y - q.y;
            return dx * dx + dy * dy;
        }
    }
}

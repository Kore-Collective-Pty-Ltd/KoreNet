using System;
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public sealed class GyroRebalancer : IGyroRebalancer
    {
        public RebalancePlan Optimize(IEnumerable<InstitutionPosition> positions, GyroParams parameters)
        {
            var list = (positions ?? Enumerable.Empty<InstitutionPosition>()).ToList();
            var flows = new List<TripleFlow>();
            if (list.Count < 3) return new RebalancePlan(flows);

            double sigma = parameters?.Sigma > 0 ? parameters.Sigma : 1d;
            double sigma2 = sigma * sigma;

            for (int i = 0; i < list.Count - 2; i++)
            {
                for (int j = i + 1; j < list.Count - 1; j++)
                {
                    for (int k = j + 1; k < list.Count; k++)
                    {
                        var ri = list[i].RiskAdjustedLiquidity;
                        var rj = list[j].RiskAdjustedLiquidity;
                        var rk = list[k].RiskAdjustedLiquidity;

                        double avg = (ri + rj + rk) / 3d;
                        double di = Math.Abs(ri - avg);
                        double dj = Math.Abs(rj - avg);
                        double dk = Math.Abs(rk - avg);
                        double dist2 = di * di + dj * dj + dk * dk;
                        double kernel = Math.Exp(-dist2 / sigma2);
                        double delta = kernel * (ri + rj + rk) / 3d;

                        if (delta > 0)
                        {
                            flows.Add(new TripleFlow(list[i].InstitutionId, list[j].InstitutionId, list[k].InstitutionId, delta));
                        }
                    }
                }
            }

            return new RebalancePlan(flows);
        }
    }
}

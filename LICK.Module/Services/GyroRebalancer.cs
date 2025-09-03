using System;
using System.Collections.Generic;
using System.Linq;
using LICK.Module.Abstractions;
using LICK.Module.Models;

namespace LICK.Module.Services
{
    public class GyroRebalancer : IGyroRebalancer
    {
        public RebalancePlan Compute(GyroParams p, IReadOnlyList<InstitutionLiquidity> institutions)
        {
            var plan = new RebalancePlan();
            if (institutions.Count < 2) return plan;

            double avg = institutions.Average(x => x.Liquidity);
            var surplus = institutions.Select(x => (x.InstitutionId, amt: Math.Max(0, x.Liquidity - avg))).ToList();
            var deficit = institutions.Select(x => (x.InstitutionId, amt: Math.Max(0, avg - x.Liquidity))).ToList();

            int i = 0, j = 0;
            while (i < surplus.Count && j < deficit.Count)
            {
                var take = Math.Min(surplus[i].amt, deficit[j].amt);
                if (take > 0)
                {
                    var kernel = Math.Exp(-1.0 / Math.Max(1e-6, p.Sigma * p.Sigma));
                    plan.Flows.Add((surplus[i].InstitutionId, deficit[j].InstitutionId, take * kernel));
                }
                surplus[i] = (surplus[i].InstitutionId, surplus[i].amt - take);
                deficit[j] = (deficit[j].InstitutionId, deficit[j].amt - take);
                if (surplus[i].amt <= 1e-9) i++;
                if (deficit[j].amt <= 1e-9) j++;
            }

            return plan;
        }
    }
}

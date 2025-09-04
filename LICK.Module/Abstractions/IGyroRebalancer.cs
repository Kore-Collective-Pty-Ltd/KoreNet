using System.Collections.Generic;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IGyroRebalancer
    {
        Models.RebalancePlan Optimize(IEnumerable<Models.InstitutionPosition> positions, Models.GyroParams parameters);
        RebalancePlan Compute(GyroParams p, IReadOnlyList<InstitutionLiquidity> institutions);
    }
}

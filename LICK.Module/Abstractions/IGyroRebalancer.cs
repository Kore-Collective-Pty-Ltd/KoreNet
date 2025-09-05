using System.Collections.Generic;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IGyroRebalancer
    {
        RebalancePlan Optimize(IEnumerable<InstitutionPosition> positions, GyroParams parameters);
        RebalancePlan Compute(GyroParams p, IReadOnlyList<InstitutionLiquidity> institutions);
    }
}

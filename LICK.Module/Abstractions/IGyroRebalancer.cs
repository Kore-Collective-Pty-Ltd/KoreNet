<<<<<<< HEAD
using System.Collections.Generic;

namespace LICK.Module.Abstractions
{
    public interface IGyroRebalancer
    {
        Models.RebalancePlan Optimize(IEnumerable<Models.InstitutionPosition> positions, Models.GyroParams parameters);
    }
}
||||||| merged common ancestors
=======
using System.Collections.Generic;
using LICK.Module.Models;

namespace LICK.Module.Abstractions
{
    public interface IGyroRebalancer
    {
        RebalancePlan Compute(GyroParams p, IReadOnlyList<InstitutionLiquidity> institutions);
    }
}
>>>>>>> origin/main

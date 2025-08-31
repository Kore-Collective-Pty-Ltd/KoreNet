using System.Collections.Generic;

namespace LICK.Module.Abstractions
{
    public interface IGyroRebalancer
    {
        Models.RebalancePlan Optimize(IEnumerable<Models.InstitutionPosition> positions, Models.GyroParams parameters);
    }
}

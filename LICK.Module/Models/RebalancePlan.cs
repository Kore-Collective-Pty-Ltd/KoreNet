using System.Collections.Generic;

namespace LICK.Module.Models
{
    public class RebalancePlan
    {
        public List<(string fromId, string toId, double amount)> Flows { get; set; } = new();
    }
}

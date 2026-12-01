using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed class RebalancePlan
    {
        public List<(string fromId, string toId, double amount)> Flows { get; set; } = new();
   
        public RebalancePlan(IReadOnlyList<TripleFlow> flows)
        {
            Flows = (List<(string fromId, string toId, double amount)>)flows;
        }
    }

    public sealed record InstitutionPosition(string InstitutionId, double RiskAdjustedLiquidity);

    public sealed record TripleFlow(string I, string J, string K, double Delta);
}       


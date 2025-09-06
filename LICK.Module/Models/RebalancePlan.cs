using System.Collections.Generic;

namespace LICK.Module.Models
{
    public sealed class RebalancePlan
    {
        public IReadOnlyList<TripleFlow> Flows { get; init; }
        public List<(string fromId, string toId, double amount)> FlowsList { get; set; } = new();
        
        public RebalancePlan(IReadOnlyList<TripleFlow> flows)
        {
            Flows = flows;
        }
    }


    public sealed record InstitutionPosition(string InstitutionId, double RiskAdjustedLiquidity);

    public sealed record TripleFlow(string I, string J, string K, double Delta);
}

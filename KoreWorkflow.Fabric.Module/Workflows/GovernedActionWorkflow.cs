using Elsa.Workflows;
using Elsa.Workflows.Activities;
using KoreWorkflow.Fabric.Data;

namespace KoreWorkflow.Fabric.Workflows;

/// <summary>
/// Durable pipeline every fabric action runs through: approval gate → signing gate → idempotent execution
/// with retries and dead-letter. Gates with a zero quorum pass straight through.
/// </summary>
public sealed class GovernedActionWorkflow : WorkflowBase
{
    public const string DefinitionId = "kwf.governed-action";
    public const string RunIdInput = "RunId";

    protected override void Build(IWorkflowBuilder builder)
    {
        builder.WithDefinitionId(DefinitionId);
        builder.Name = "KoreNet governed action";
        builder.Root = new Sequence
        {
            Activities =
            {
                new FabricGate { Kind = GateKind.Approval },
                new FabricGate { Kind = GateKind.Signing },
                new ExecuteFabricAction(),
            },
        };
    }
}

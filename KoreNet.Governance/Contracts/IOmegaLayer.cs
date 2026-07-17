using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// An omega layer evaluator. There are 3 mandatory omega layers:
/// Reflexive, Teleological, and SovereignFoundational.
/// </summary>
public interface IOmegaLayer
{
    /// <summary>Name of this omega layer.</summary>
    string Name { get; }

    /// <summary>Execution order (1-3).</summary>
    int Order { get; }

    /// <summary>Evaluate the transaction context against this omega layer's rules.</summary>
    Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default);
}

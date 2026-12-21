using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// A banking layer evaluator. There are 12 mandatory banking layers
/// that every transaction must pass through.
/// </summary>
public interface IBankingLayer
{
    /// <summary>Name of this banking layer.</summary>
    string Name { get; }

    /// <summary>Execution order (1-12).</summary>
    int Order { get; }

    /// <summary>Evaluate the transaction context against this banking layer's rules.</summary>
    Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default);
}

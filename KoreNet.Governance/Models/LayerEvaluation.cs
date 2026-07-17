using KoreNet.Governance.Enums;

namespace KoreNet.Governance.Models;

/// <summary>
/// Result from a single banking or omega layer evaluation.
/// </summary>
public sealed class LayerEvaluation
{
    /// <summary>Name of the layer (e.g., Liquidity, CapitalAdequacy, Reflexive).</summary>
    public string LayerName { get; set; } = string.Empty;

    /// <summary>Execution order of the layer.</summary>
    public int Order { get; set; }

    /// <summary>Whether this is a banking layer or omega layer.</summary>
    public string LayerType { get; set; } = string.Empty;

    /// <summary>Evaluation status of this layer.</summary>
    public LayerEvaluationStatus Status { get; set; }

    /// <summary>Reason code for this layer's decision.</summary>
    public string ReasonCode { get; set; } = string.Empty;

    /// <summary>Detailed reason description.</summary>
    public string ReasonDescription { get; set; } = string.Empty;

    /// <summary>Severity of findings from this layer.</summary>
    public GovernanceSeverity Severity { get; set; }

    /// <summary>Whether this layer recommends blocking the transaction.</summary>
    public bool IsBlocking { get; set; }

    /// <summary>Evaluation duration for this layer in milliseconds.</summary>
    public double DurationMs { get; set; }

    /// <summary>Additional data points produced by this layer.</summary>
    public Dictionary<string, string> DataPoints { get; set; } = new();

    /// <summary>Conditions required by this layer.</summary>
    public List<GovernanceCondition> Conditions { get; set; } = new();

    /// <summary>Timestamp of this layer evaluation.</summary>
    public DateTimeOffset EvaluatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

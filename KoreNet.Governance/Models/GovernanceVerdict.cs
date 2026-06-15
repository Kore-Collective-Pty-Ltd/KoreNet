using KoreNet.Governance.Enums;

namespace KoreNet.Governance.Models;

/// <summary>
/// The immutable, signable verdict produced by the composite governance engine.
/// Every transaction evaluation produces exactly one GovernanceVerdict.
/// </summary>
public sealed class GovernanceVerdict
{
    /// <summary>Unique evaluation identifier.</summary>
    public string EvaluationId { get; set; } = Guid.NewGuid().ToString("N");

    /// <summary>Whether the transaction is allowed to proceed.</summary>
    public bool Allowed { get; set; }

    /// <summary>The composite governance decision.</summary>
    public GovernanceDecision Decision { get; set; }

    /// <summary>Primary reason code for the decision.</summary>
    public string ReasonCode { get; set; } = string.Empty;

    /// <summary>Human-readable reason description.</summary>
    public string ReasonDescription { get; set; } = string.Empty;

    /// <summary>Severity of the most critical finding.</summary>
    public GovernanceSeverity Severity { get; set; }

    /// <summary>Results from all 12 banking layer evaluations.</summary>
    public List<LayerEvaluation> BankingLayerResults { get; set; } = new();

    /// <summary>Results from all 3 omega layer evaluations.</summary>
    public List<LayerEvaluation> OmegaLayerResults { get; set; } = new();

    /// <summary>Conditions that must be met if decision is AllowWithConditions.</summary>
    public List<GovernanceCondition> Conditions { get; set; } = new();

    /// <summary>Correlation ID linking to the transaction.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>Transaction ID that was evaluated.</summary>
    public string TransactionId { get; set; } = string.Empty;

    /// <summary>Timestamp of the evaluation.</summary>
    public DateTimeOffset EvaluatedAtUtc { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>Identity of the service/host that performed the evaluation.</summary>
    public string EvaluatedBy { get; set; } = string.Empty;

    /// <summary>SHA-256 hash of the canonical evaluation payload.</summary>
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Merkle root if part of a batch evaluation.</summary>
    public string? MerkleRoot { get; set; }

    /// <summary>Total evaluation duration in milliseconds.</summary>
    public double EvaluationDurationMs { get; set; }

    /// <summary>Whether this verdict is from a settlement release revalidation.</summary>
    public bool IsRevalidation { get; set; }

    /// <summary>The signable canonical JSON representation of this verdict.</summary>
    public string GetSignablePayload()
    {
        return System.Text.Json.JsonSerializer.Serialize(new
        {
            EvaluationId,
            Decision = Decision.ToString(),
            TransactionId,
            CorrelationId,
            ReasonCode,
            Severity = Severity.ToString(),
            Allowed,
            IsRevalidation,
            EvaluatedAtUtc = EvaluatedAtUtc.ToString("O"),
            BankingLayerCount = BankingLayerResults.Count,
            OmegaLayerCount = OmegaLayerResults.Count,
            ConditionCount = Conditions.Count
        }, new System.Text.Json.JsonSerializerOptions { WriteIndented = false });
    }
}

using KoreNet.Governance.Enums;

namespace KoreNet.Governance.Models;

/// <summary>
/// Immutable audit record persisted for every governance evaluation.
/// Stored in PostgreSQL governance_audit_records table.
/// </summary>
public sealed class GovernanceAuditRecord
{
    /// <summary>Primary key.</summary>
    public long Id { get; set; }

    /// <summary>Unique evaluation identifier.</summary>
    public string EvaluationId { get; set; } = string.Empty;

    /// <summary>Transaction identifier.</summary>
    public string TransactionId { get; set; } = string.Empty;

    /// <summary>Correlation identifier.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>Operation type evaluated.</summary>
    public string OperationType { get; set; } = string.Empty;

    /// <summary>Final governance decision.</summary>
    public GovernanceDecision Decision { get; set; }

    /// <summary>Whether the transaction was allowed.</summary>
    public bool Allowed { get; set; }

    /// <summary>Primary reason code.</summary>
    public string ReasonCode { get; set; } = string.Empty;

    /// <summary>Severity of the most critical finding.</summary>
    public GovernanceSeverity Severity { get; set; }

    /// <summary>Serialized banking layer results JSON.</summary>
    public string BankingLayerResultsJson { get; set; } = "[]";

    /// <summary>Serialized omega layer results JSON.</summary>
    public string OmegaLayerResultsJson { get; set; } = "[]";

    /// <summary>Serialized conditions JSON.</summary>
    public string ConditionsJson { get; set; } = "[]";

    /// <summary>Serialized full transaction context JSON.</summary>
    public string TransactionContextJson { get; set; } = "{}";

    /// <summary>SHA-256 hash of the canonical verdict payload.</summary>
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Merkle root if part of a batch.</summary>
    public string? MerkleRoot { get; set; }

    /// <summary>Total evaluation duration in milliseconds.</summary>
    public double EvaluationDurationMs { get; set; }

    /// <summary>Currency of the transaction.</summary>
    public string Currency { get; set; } = string.Empty;

    /// <summary>Amount of the transaction.</summary>
    public decimal Amount { get; set; }

    /// <summary>Whether this is a revalidation (settlement release gate).</summary>
    public bool IsRevalidation { get; set; }

    /// <summary>Actor who initiated the transaction.</summary>
    public string? ActorUserId { get; set; }

    /// <summary>Service that initiated the transaction.</summary>
    public string? ActorServiceId { get; set; }

    /// <summary>Host that performed the evaluation.</summary>
    public string EvaluatedBy { get; set; } = string.Empty;

    /// <summary>Timestamp of evaluation.</summary>
    public DateTimeOffset EvaluatedAtUtc { get; set; }

    /// <summary>Timestamp of audit record creation.</summary>
    public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

namespace Fabric.Data.Data.Models;

/// <summary>
/// Persisted B.R.Y.A.N. risk score (migrated from BRYAN.Module's private store
/// into the shared Fabric data layer).
/// </summary>
public sealed class BryanRiskScoreEntity
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string RequestId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public decimal Score { get; set; }
    public string RiskBand { get; set; } = string.Empty;
    public string RiskFactorsJson { get; set; } = "[]";
    public string Recommendation { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public DateTimeOffset ScoredAt { get; set; } = DateTimeOffset.UtcNow;
}

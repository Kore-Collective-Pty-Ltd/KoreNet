using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Remediation record for every failed or warning condition.
/// Persisted in readiness_exceptions schema.
/// </summary>
public sealed class RemediationRecord : BaseEntity
{
    public Guid RunId { get; private set; }
    public ReadinessDomain Domain { get; private set; }
    public string EntityReference { get; private set; } = string.Empty;
    public string IssueType { get; private set; } = string.Empty;
    public RemediationSeverity Severity { get; private set; }
    public bool BlockerFlag { get; private set; }
    public string RecommendedAction { get; private set; } = string.Empty;
    public string OwnerModule { get; private set; } = string.Empty;
    public string? DependentComponentsJson { get; private set; }
    public string? DependencyChainJson { get; private set; }
    public bool IsResolved { get; private set; }
    public DateTime? ResolvedAt { get; private set; }
    public string? ResolvedBy { get; private set; }
    public string? ResolutionNotes { get; private set; }

    private RemediationRecord() { }

    public static RemediationRecord Create(
        Guid tenantId,
        Guid runId,
        ReadinessDomain domain,
        string entityReference,
        string issueType,
        RemediationSeverity severity,
        bool blockerFlag,
        string recommendedAction,
        string ownerModule,
        string? dependentComponentsJson = null,
        string? dependencyChainJson = null,
        string actor = "readiness-engine")
    {
        var record = new RemediationRecord
        {
            RunId = runId,
            Domain = domain,
            EntityReference = entityReference,
            IssueType = issueType,
            Severity = severity,
            BlockerFlag = blockerFlag,
            RecommendedAction = recommendedAction,
            OwnerModule = ownerModule,
            DependentComponentsJson = dependentComponentsJson,
            DependencyChainJson = dependencyChainJson,
            IsResolved = false
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void MarkResolved(string resolvedBy, string? resolutionNotes = null)
    {
        IsResolved = true;
        ResolvedAt = DateTime.UtcNow;
        ResolvedBy = resolvedBy;
        ResolutionNotes = resolutionNotes;
        SetAudit(resolvedBy);
    }
}

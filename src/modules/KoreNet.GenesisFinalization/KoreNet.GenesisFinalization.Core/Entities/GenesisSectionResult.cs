using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Tracks the execution result of each Genesis section (1-18).
/// Persisted in genesis_core schema.
/// </summary>
public sealed class GenesisSectionResult : BaseEntity
{
    public Guid RunId { get; private set; }
    public GenesisSection Section { get; private set; }
    public SectionStatus Status { get; private set; }
    public int EntitiesCreated { get; private set; }
    public int EntitiesUpdated { get; private set; }
    public int ErrorCount { get; private set; }
    public DateTime StartedAt { get; private set; }
    public DateTime? CompletedAt { get; private set; }
    public string? DetailJson { get; private set; }
    public string? ErrorJson { get; private set; }

    private GenesisSectionResult() { }

    public static GenesisSectionResult Create(
        Guid tenantId,
        Guid runId,
        GenesisSection section,
        string actor = "genesis-engine")
    {
        var result = new GenesisSectionResult
        {
            RunId = runId,
            Section = section,
            Status = SectionStatus.InProgress,
            StartedAt = DateTime.UtcNow
        };
        result.SetTenant(tenantId);
        result.SetAudit(actor);
        return result;
    }

    public void Complete(
        int entitiesCreated,
        int entitiesUpdated,
        string? detailJson,
        string actor = "genesis-engine")
    {
        Status = SectionStatus.Completed;
        EntitiesCreated = entitiesCreated;
        EntitiesUpdated = entitiesUpdated;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }

    public void Fail(
        int errorCount,
        string? errorJson,
        string actor = "genesis-engine")
    {
        Status = SectionStatus.Failed;
        ErrorCount = errorCount;
        CompletedAt = DateTime.UtcNow;
        ErrorJson = errorJson;
        SetAudit(actor);
    }

    public void Skip(
        string? detailJson,
        string actor = "genesis-engine")
    {
        Status = SectionStatus.Skipped;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }
}

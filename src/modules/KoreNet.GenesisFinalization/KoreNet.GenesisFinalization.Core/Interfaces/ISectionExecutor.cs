using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;

namespace KoreNet.GenesisFinalization.Core.Interfaces;

/// <summary>
/// Executes a single Genesis section.
/// </summary>
public interface ISectionExecutor
{
    GenesisSection Section { get; }
    int Order { get; }
    Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default);
}

/// <summary>
/// Result of executing a single Genesis section.
/// </summary>
public sealed class SectionExecutionResult
{
    public GenesisSection Section { get; init; }
    public SectionStatus Status { get; init; }
    public int EntitiesCreated { get; init; }
    public int EntitiesUpdated { get; init; }
    public int ErrorCount { get; init; }
    public string? DetailJson { get; init; }
    public string? ErrorJson { get; init; }
}

/// <summary>
/// Shared context for Genesis execution — passed to all section executors.
/// </summary>
public sealed class GenesisExecutionContext
{
    public Guid TenantId { get; init; }
    public Guid RunId { get; init; }
    public string CorrelationId { get; init; } = string.Empty;

    // Cross-section references set during execution
    public Guid InstitutionId { get; set; }
    public Guid SignatoryId { get; set; }
    public Guid TreasuryRootId { get; set; }
    public Dictionary<string, Guid> TreasuryDeskIds { get; } = new();
    public Dictionary<string, Guid> AccountIds { get; } = new();
    public Dictionary<string, Guid> VaultIds { get; } = new();
    public Dictionary<string, Guid> CorridorIds { get; } = new();
    public Dictionary<string, Guid> ToggleIds { get; } = new();
    public Dictionary<string, Guid> LiquidityRouteIds { get; } = new();
    public Dictionary<string, Guid> LedgerMergeJobIds { get; } = new();
    public Dictionary<string, Guid> LedgerSyncEventIds { get; } = new();
}

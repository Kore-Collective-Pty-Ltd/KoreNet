using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Operational toggle state record.
/// Persisted in genesis_toggles schema.
/// </summary>
public sealed class ToggleRecord : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public string ToggleName { get; private set; } = string.Empty;
    public StanlibToggle ToggleType { get; private set; }
    public bool IsEnabled { get; private set; }
    public string? DependencyGraphJson { get; private set; }
    public string? ApprovalPathJson { get; private set; }
    public string? EnvironmentScope { get; private set; }

    private ToggleRecord() { }

    public static ToggleRecord Create(
        Guid tenantId,
        Guid institutionId,
        string toggleName,
        StanlibToggle toggleType,
        bool isEnabled,
        string actor = "genesis-engine")
    {
        var record = new ToggleRecord
        {
            InstitutionId = institutionId,
            ToggleName = toggleName,
            ToggleType = toggleType,
            IsEnabled = isEnabled,
            EnvironmentScope = "Production"
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void Enable(string actor = "genesis-engine")
    {
        IsEnabled = true;
        SetAudit(actor);
    }

    public void Disable(string actor = "genesis-engine")
    {
        IsEnabled = false;
        SetAudit(actor);
    }

    public void SetDependencyGraph(string graphJson, string actor = "genesis-engine")
    {
        DependencyGraphJson = graphJson;
        SetAudit(actor);
    }

    public void SetApprovalPath(string pathJson, string actor = "genesis-engine")
    {
        ApprovalPathJson = pathJson;
        SetAudit(actor);
    }
}

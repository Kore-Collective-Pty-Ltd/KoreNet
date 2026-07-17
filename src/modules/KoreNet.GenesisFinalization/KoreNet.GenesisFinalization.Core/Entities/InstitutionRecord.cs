using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Institutional registration record.
/// Persisted in institution_core schema.
/// </summary>
public sealed class InstitutionRecord : BaseEntity
{
    public string InstitutionName { get; private set; } = string.Empty;
    public string Country { get; private set; } = string.Empty;
    public InstitutionType Type { get; private set; }
    public bool RegisteredInGovernance { get; private set; }
    public bool RegisteredInTreasury { get; private set; }
    public bool RegisteredInVault { get; private set; }
    public bool RegisteredInRouter { get; private set; }
    public bool RegisteredInLedger { get; private set; }
    public bool RegisteredInCompliance { get; private set; }
    public bool RegisteredInPulse { get; private set; }
    public bool IsActive { get; private set; }
    public string? MetadataJson { get; private set; }

    private InstitutionRecord() { }

    public static InstitutionRecord Create(
        Guid tenantId,
        string institutionName,
        string country,
        InstitutionType type,
        string actor = "genesis-engine")
    {
        var record = new InstitutionRecord
        {
            InstitutionName = institutionName,
            Country = country,
            Type = type,
            IsActive = true
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void RegisterInSystem(
        bool governance, bool treasury, bool vault,
        bool router, bool ledger, bool compliance, bool pulse,
        string actor = "genesis-engine")
    {
        RegisteredInGovernance = governance;
        RegisteredInTreasury = treasury;
        RegisteredInVault = vault;
        RegisteredInRouter = router;
        RegisteredInLedger = ledger;
        RegisteredInCompliance = compliance;
        RegisteredInPulse = pulse;
        SetAudit(actor);
    }

    public void SetMetadata(string metadataJson, string actor = "genesis-engine")
    {
        MetadataJson = metadataJson;
        SetAudit(actor);
    }
}

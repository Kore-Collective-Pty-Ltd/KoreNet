using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Treasury structure and desk configuration.
/// Persisted in genesis_treasury schema.
/// </summary>
public sealed class TreasuryProfile : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public string TreasuryName { get; private set; } = string.Empty;
    public bool IsRoot { get; private set; }
    public Guid? ParentTreasuryId { get; private set; }
    public TreasuryDesk? Desk { get; private set; }
    public bool IsActive { get; private set; }
    public string? RulesJson { get; private set; }
    public string? AccountMappingsJson { get; private set; }

    private TreasuryProfile() { }

    public static TreasuryProfile CreateRoot(
        Guid tenantId,
        Guid institutionId,
        string treasuryName,
        string actor = "genesis-engine")
    {
        var profile = new TreasuryProfile
        {
            InstitutionId = institutionId,
            TreasuryName = treasuryName,
            IsRoot = true,
            IsActive = true
        };
        profile.SetTenant(tenantId);
        profile.SetAudit(actor);
        return profile;
    }

    public static TreasuryProfile CreateDesk(
        Guid tenantId,
        Guid institutionId,
        Guid parentTreasuryId,
        string deskName,
        TreasuryDesk desk,
        string actor = "genesis-engine")
    {
        var profile = new TreasuryProfile
        {
            InstitutionId = institutionId,
            TreasuryName = deskName,
            IsRoot = false,
            ParentTreasuryId = parentTreasuryId,
            Desk = desk,
            IsActive = true
        };
        profile.SetTenant(tenantId);
        profile.SetAudit(actor);
        return profile;
    }

    public void SetRules(string rulesJson, string actor = "genesis-engine")
    {
        RulesJson = rulesJson;
        SetAudit(actor);
    }

    public void SetAccountMappings(string accountMappingsJson, string actor = "genesis-engine")
    {
        AccountMappingsJson = accountMappingsJson;
        SetAudit(actor);
    }
}

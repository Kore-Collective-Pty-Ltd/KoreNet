using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Correspondent corridor record.
/// Persisted in genesis_corridors schema.
/// </summary>
public sealed class CorridorRecord : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public CorrespondentInstitution Correspondent { get; private set; }
    public string CorridorName { get; private set; } = string.Empty;
    public bool IsActive { get; private set; }
    public bool IsBidirectional { get; private set; }
    public string? SupportedRailsJson { get; private set; }
    public string? CurrencyRoutesJson { get; private set; }
    public string? SettlementRulesJson { get; private set; }
    public string? ComplianceProfileJson { get; private set; }
    public string? OperatingWindowsJson { get; private set; }
    public string? AccountMappingsJson { get; private set; }
    public bool ToggleExists { get; private set; }
    public bool ActivationPrerequisitesMet { get; private set; }

    private CorridorRecord() { }

    public static CorridorRecord Create(
        Guid tenantId,
        Guid institutionId,
        CorrespondentInstitution correspondent,
        string corridorName,
        PaymentRailType[] supportedRails,
        string actor = "genesis-engine")
    {
        var record = new CorridorRecord
        {
            InstitutionId = institutionId,
            Correspondent = correspondent,
            CorridorName = corridorName,
            IsBidirectional = true,
            IsActive = false,
            SupportedRailsJson = System.Text.Json.JsonSerializer.Serialize(
                supportedRails.Select(r => r.ToString()).ToArray()),
            ToggleExists = true
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void SetCurrencyRoutes(string routesJson, string actor = "genesis-engine")
    {
        CurrencyRoutesJson = routesJson;
        SetAudit(actor);
    }

    public void SetSettlementRules(string rulesJson, string actor = "genesis-engine")
    {
        SettlementRulesJson = rulesJson;
        SetAudit(actor);
    }

    public void SetComplianceProfile(string profileJson, string actor = "genesis-engine")
    {
        ComplianceProfileJson = profileJson;
        SetAudit(actor);
    }

    public void SetOperatingWindows(string windowsJson, string actor = "genesis-engine")
    {
        OperatingWindowsJson = windowsJson;
        SetAudit(actor);
    }

    public void SetAccountMappings(string mappingsJson, string actor = "genesis-engine")
    {
        AccountMappingsJson = mappingsJson;
        SetAudit(actor);
    }

    public void Activate(string actor = "genesis-engine")
    {
        IsActive = true;
        ActivationPrerequisitesMet = true;
        SetAudit(actor);
    }
}

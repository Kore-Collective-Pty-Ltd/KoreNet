using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Vault topology record.
/// Persisted in genesis_vaults schema.
/// </summary>
public sealed class VaultRecord : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public StanlibVault VaultType { get; private set; }
    public string VaultName { get; private set; } = string.Empty;
    public bool IsActive { get; private set; }
    public Guid? TreasuryBindingId { get; private set; }
    public Guid? SignatoryPolicyId { get; private set; }
    public string? CurrencyBucketsJson { get; private set; }
    public string? AccountPairingJson { get; private set; }
    public string? RoutingRulesJson { get; private set; }
    public string? LiquidityThresholdsJson { get; private set; }
    public string? ReserveBuffersJson { get; private set; }
    public string? CapabilitiesJson { get; private set; }

    private VaultRecord() { }

    public static VaultRecord Create(
        Guid tenantId,
        Guid institutionId,
        StanlibVault vaultType,
        string vaultName,
        VaultCapability[] capabilities,
        string actor = "genesis-engine")
    {
        var record = new VaultRecord
        {
            InstitutionId = institutionId,
            VaultType = vaultType,
            VaultName = vaultName,
            IsActive = true,
            CapabilitiesJson = System.Text.Json.JsonSerializer.Serialize(
                capabilities.Select(c => c.ToString()).ToArray())
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void BindTreasury(Guid treasuryId, string actor = "genesis-engine")
    {
        TreasuryBindingId = treasuryId;
        SetAudit(actor);
    }

    public void SetSignatoryPolicy(Guid signatoryId, string actor = "genesis-engine")
    {
        SignatoryPolicyId = signatoryId;
        SetAudit(actor);
    }

    public void SetCurrencyBuckets(string bucketsJson, string actor = "genesis-engine")
    {
        CurrencyBucketsJson = bucketsJson;
        SetAudit(actor);
    }

    public void SetAccountPairing(string pairingJson, string actor = "genesis-engine")
    {
        AccountPairingJson = pairingJson;
        SetAudit(actor);
    }

    public void SetRoutingRules(string rulesJson, string actor = "genesis-engine")
    {
        RoutingRulesJson = rulesJson;
        SetAudit(actor);
    }

    public void SetLiquidityThresholds(string thresholdsJson, string actor = "genesis-engine")
    {
        LiquidityThresholdsJson = thresholdsJson;
        SetAudit(actor);
    }

    public void SetReserveBuffers(string buffersJson, string actor = "genesis-engine")
    {
        ReserveBuffersJson = buffersJson;
        SetAudit(actor);
    }
}

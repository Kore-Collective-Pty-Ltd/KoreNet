using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Account structure record for Stanlib topology.
/// Persisted in genesis_accounts schema.
/// </summary>
public sealed class AccountRecord : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public AccountClass AccountClass { get; private set; }
    public CurrencyCode Currency { get; private set; }
    public string AccountLabel { get; private set; } = string.Empty;
    public string? AccountNumber { get; private set; }
    public bool IsAccountNumberRegistered { get; private set; }
    public Guid? SignatoryId { get; private set; }
    public Guid? TreasuryProfileId { get; private set; }
    public Guid? VaultId { get; private set; }
    public Guid? CorridorId { get; private set; }
    public bool IsActive { get; private set; }
    public string? RestrictionsJson { get; private set; }
    public string? MetadataJson { get; private set; }

    private AccountRecord() { }

    public static AccountRecord Create(
        Guid tenantId,
        Guid institutionId,
        AccountClass accountClass,
        CurrencyCode currency,
        string accountLabel,
        string actor = "genesis-engine")
    {
        var record = new AccountRecord
        {
            InstitutionId = institutionId,
            AccountClass = accountClass,
            Currency = currency,
            AccountLabel = accountLabel,
            IsActive = true
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void AssignSignatory(Guid signatoryId, string actor = "genesis-engine")
    {
        SignatoryId = signatoryId;
        SetAudit(actor);
    }

    public void AssignTreasury(Guid treasuryProfileId, string actor = "genesis-engine")
    {
        TreasuryProfileId = treasuryProfileId;
        SetAudit(actor);
    }

    public void AssignVault(Guid vaultId, string actor = "genesis-engine")
    {
        VaultId = vaultId;
        SetAudit(actor);
    }

    public void AssignCorridor(Guid corridorId, string actor = "genesis-engine")
    {
        CorridorId = corridorId;
        SetAudit(actor);
    }

    public void RegisterAccountNumber(string accountNumber, string actor = "genesis-engine")
    {
        AccountNumber = accountNumber;
        IsAccountNumberRegistered = true;
        SetAudit(actor);
    }
}

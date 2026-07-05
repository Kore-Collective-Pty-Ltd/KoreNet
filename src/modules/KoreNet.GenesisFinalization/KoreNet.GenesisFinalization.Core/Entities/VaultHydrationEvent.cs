using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Vault hydration event record.
/// Persisted in genesis_vaults schema.
/// </summary>
public sealed class VaultHydrationEvent : BaseEntity
{
    public Guid RunId { get; private set; }
    public Guid VaultId { get; private set; }
    public StanlibVault VaultType { get; private set; }
    public string EventType { get; private set; } = string.Empty;
    public bool IsSuccessful { get; private set; }
    public string? DetailJson { get; private set; }

    private VaultHydrationEvent() { }

    public static VaultHydrationEvent Create(
        Guid tenantId,
        Guid runId,
        Guid vaultId,
        StanlibVault vaultType,
        string eventType,
        bool isSuccessful,
        string? detailJson,
        string actor = "genesis-engine")
    {
        var evt = new VaultHydrationEvent
        {
            RunId = runId,
            VaultId = vaultId,
            VaultType = vaultType,
            EventType = eventType,
            IsSuccessful = isSuccessful,
            DetailJson = detailJson
        };
        evt.SetTenant(tenantId);
        evt.SetAudit(actor);
        return evt;
    }
}

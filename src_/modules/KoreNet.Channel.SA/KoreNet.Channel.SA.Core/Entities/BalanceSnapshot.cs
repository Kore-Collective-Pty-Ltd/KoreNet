using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Channel.SA.Core.Entities;

public sealed class BalanceSnapshot : AppendOnlyEntity
{
    public string AccountHash { get; private set; } = string.Empty;
    public decimal ObservedBalance { get; private set; }
    public DateTime ObservedAt { get; private set; } = DateTime.UtcNow;

    private BalanceSnapshot() { }

    public static BalanceSnapshot Create(
        Guid tenantId, string accountHash, decimal observedBalance, string actor = "system")
    {
        var snap = new BalanceSnapshot
        {
            AccountHash = accountHash,
            ObservedBalance = Math.Round(observedBalance, 4)
        };
        snap.SetTenant(tenantId);
        snap.SetCreatedBy(actor);
        return snap;
    }
}

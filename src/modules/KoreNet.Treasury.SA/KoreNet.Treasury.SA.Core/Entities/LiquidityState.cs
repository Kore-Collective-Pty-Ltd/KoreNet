using KoreNet.Treasury.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Treasury.SA.Core.Entities;

public sealed class LiquidityState : BaseEntity
{
    public string Bank { get; private set; } = string.Empty;
    public PasaRailType Rail { get; private set; }
    public decimal Available { get; private set; }
    public decimal Reserved { get; private set; }
    public DateTime UpdatedAt { get; private set; } = DateTime.UtcNow;

    private LiquidityState() { }

    public static LiquidityState Create(
        Guid tenantId, string bank, PasaRailType rail,
        decimal available, decimal reserved, string actor = "system")
    {
        var state = new LiquidityState
        {
            Bank = bank,
            Rail = rail,
            Available = Math.Round(available, 4),
            Reserved = Math.Round(reserved, 4)
        };
        state.SetTenant(tenantId);
        state.SetAudit(actor);
        return state;
    }

    public void UpdateBalances(decimal available, decimal reserved, string actor)
    {
        Available = Math.Round(available, 4);
        Reserved = Math.Round(reserved, 4);
        UpdatedAt = DateTime.UtcNow;
        SetAudit(actor);
    }
}

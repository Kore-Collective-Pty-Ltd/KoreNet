using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Treasury liquidity routing configuration.
/// Persisted in genesis_treasury schema.
/// </summary>
public sealed class LiquidityRoute : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public LiquidityRouteDirection Direction { get; private set; }
    public string RouteName { get; private set; } = string.Empty;
    public bool IsActive { get; private set; }
    public string? LiquidityBandsJson { get; private set; }
    public string? ReserveProtectionJson { get; private set; }
    public string? ExposureCapsJson { get; private set; }
    public string? CurrencyPreferencesJson { get; private set; }

    private LiquidityRoute() { }

    public static LiquidityRoute Create(
        Guid tenantId,
        Guid institutionId,
        LiquidityRouteDirection direction,
        string routeName,
        string actor = "genesis-engine")
    {
        var route = new LiquidityRoute
        {
            InstitutionId = institutionId,
            Direction = direction,
            RouteName = routeName,
            IsActive = true
        };
        route.SetTenant(tenantId);
        route.SetAudit(actor);
        return route;
    }

    public void SetLiquidityBands(string bandsJson, string actor = "genesis-engine")
    {
        LiquidityBandsJson = bandsJson;
        SetAudit(actor);
    }

    public void SetReserveProtection(string protectionJson, string actor = "genesis-engine")
    {
        ReserveProtectionJson = protectionJson;
        SetAudit(actor);
    }

    public void SetExposureCaps(string capsJson, string actor = "genesis-engine")
    {
        ExposureCapsJson = capsJson;
        SetAudit(actor);
    }

    public void SetCurrencyPreferences(string preferencesJson, string actor = "genesis-engine")
    {
        CurrencyPreferencesJson = preferencesJson;
        SetAudit(actor);
    }
}

using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 9 — Treasury Liquidity Routing.
/// Configures liquidity routing engine: Treasury→Vault→Corridor→Settlement→Treasury.
/// </summary>
public sealed class S09_TreasuryLiquidityRoutingExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.TreasuryLiquidityRouting;
    public int Order => 9;

    private readonly ILiquidityRouteRepository _routeRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S09_TreasuryLiquidityRoutingExecutor> _logger;

    public S09_TreasuryLiquidityRoutingExecutor(
        ILiquidityRouteRepository routeRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S09_TreasuryLiquidityRoutingExecutor> logger)
    {
        _routeRepo = routeRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 9: Configuring treasury liquidity routing for STANLIB");

        var existing = await _routeRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing.Count > 0)
        {
            foreach (var r in existing)
                context.LiquidityRouteIds[r.Direction.ToString()] = r.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingCount = existing.Count, action = "already_exists" })
            };
        }

        var routeDefs = new (LiquidityRouteDirection Direction, string Name)[]
        {
            (LiquidityRouteDirection.TreasuryToVault, "STANLIB_TREASURY_TO_VAULT"),
            (LiquidityRouteDirection.VaultToCorridor, "STANLIB_VAULT_TO_CORRIDOR"),
            (LiquidityRouteDirection.CorridorToSettlement, "STANLIB_CORRIDOR_TO_SETTLEMENT"),
            (LiquidityRouteDirection.SettlementToTreasury, "STANLIB_SETTLEMENT_TO_TREASURY"),
        };

        var routes = new List<LiquidityRoute>();
        foreach (var (direction, name) in routeDefs)
        {
            var route = LiquidityRoute.Create(
                context.TenantId, context.InstitutionId, direction, name);

            route.SetLiquidityBands(JsonSerializer.Serialize(new
            {
                lowBand = new { min = 0, max = 500_000, priority = "high" },
                midBand = new { min = 500_001, max = 5_000_000, priority = "normal" },
                highBand = new { min = 5_000_001, max = 50_000_000, priority = "low" }
            }));

            route.SetReserveProtection(JsonSerializer.Serialize(new
            {
                minReservePercentage = 0.10,
                reserveAlertThreshold = 0.15,
                autoReplenish = true
            }));

            route.SetExposureCaps(JsonSerializer.Serialize(new
            {
                singleTransactionMax = 10_000_000,
                dailyMax = 50_000_000,
                weeklyMax = 200_000_000
            }));

            route.SetCurrencyPreferences(JsonSerializer.Serialize(
                Enum.GetValues<CurrencyCode>().Select(c => new
                {
                    currency = c.ToString(),
                    priority = c == CurrencyCode.ZAR ? 1 : c == CurrencyCode.USD ? 2 : 3
                }).ToArray()));

            routes.Add(route);
            context.LiquidityRouteIds[direction.ToString()] = route.Id;
        }

        await _routeRepo.AddRangeAsync(routes, ct);
        await _routeRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "LiquidityRoutesConfigured", "LiquidityRoute", null,
            $"STANLIB_{routes.Count}_routes", true,
            JsonSerializer.Serialize(new { routeCount = routes.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 9 complete: {Count} liquidity routes configured", routes.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = routes.Count,
            DetailJson = JsonSerializer.Serialize(new { routeCount = routes.Count })
        };
    }
}

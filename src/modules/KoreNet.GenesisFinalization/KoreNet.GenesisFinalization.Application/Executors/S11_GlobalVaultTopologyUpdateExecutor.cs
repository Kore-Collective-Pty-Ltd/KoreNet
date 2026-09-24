using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 11 — Global Vault Topology Update.
/// Adds Stanlib vaults to global graphs: Vault Graph, Treasury Network, Liquidity Map, Settlement Mesh.
/// </summary>
public sealed class S11_GlobalVaultTopologyUpdateExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.GlobalVaultTopologyUpdate;
    public int Order => 11;

    private readonly ITopologyGraphEntryRepository _graphRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S11_GlobalVaultTopologyUpdateExecutor> _logger;

    public S11_GlobalVaultTopologyUpdateExecutor(
        ITopologyGraphEntryRepository graphRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S11_GlobalVaultTopologyUpdateExecutor> logger)
    {
        _graphRepo = graphRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 11: Updating global vault topology for STANLIB");

        var existingEntries = await _graphRepo.GetByRunIdAsync(context.RunId, ct);
        if (existingEntries.Count > 0)
        {
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingEntries = existingEntries.Count, action = "already_exists" })
            };
        }

        var entries = new List<TopologyGraphEntry>();

        // Register vaults into Global Vault Graph
        foreach (var (vaultKey, vaultId) in context.VaultIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Vault, $"STANLIB_{vaultKey}", "Vault",
                vaultId, "STANLIB", context.InstitutionId));
        }

        // Register treasury into Treasury Network
        entries.Add(TopologyGraphEntry.Create(
            context.TenantId, context.RunId,
            TopologyGraphType.Treasury, "STANLIB_TREASURY", "TreasuryRoot",
            context.TreasuryRootId, "GLOBAL_TREASURY_NETWORK", null));

        foreach (var (deskKey, deskId) in context.TreasuryDeskIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Treasury, $"STANLIB_{deskKey}", "TreasuryDesk",
                deskId, "STANLIB_TREASURY", context.TreasuryRootId));
        }

        // Register corridors into Corridor Graph
        foreach (var (corridorKey, corridorId) in context.CorridorIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Corridor, $"STANLIB_{corridorKey}", "Corridor",
                corridorId, "STANLIB", context.InstitutionId));
        }

        // Register liquidity routes into Liquidity Topology
        foreach (var (routeKey, routeId) in context.LiquidityRouteIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Liquidity, $"STANLIB_{routeKey}", "LiquidityRoute",
                routeId, "STANLIB_LIQUIDITY_MAP", null));
        }

        await _graphRepo.AddRangeAsync(entries, ct);
        await _graphRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "TopologyGraphUpdated", "TopologyGraphEntry", null,
            $"STANLIB_{entries.Count}_topology_entries", true,
            JsonSerializer.Serialize(new { entryCount = entries.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 11 complete: {Count} topology graph entries", entries.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = entries.Count,
            DetailJson = JsonSerializer.Serialize(new { entryCount = entries.Count })
        };
    }
}

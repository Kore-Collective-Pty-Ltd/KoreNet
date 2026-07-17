using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 16 — Global Topology Graph Update.
/// Updates system graphs: Bank, Vault, Treasury, Corridor, Liquidity, Account topology.
/// </summary>
public sealed class S16_TopologyGraphUpdateExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.GlobalTopologyGraphUpdate;
    public int Order => 16;

    private readonly ITopologyGraphEntryRepository _graphRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S16_TopologyGraphUpdateExecutor> _logger;

    public S16_TopologyGraphUpdateExecutor(
        ITopologyGraphEntryRepository graphRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S16_TopologyGraphUpdateExecutor> logger)
    {
        _graphRepo = graphRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 16: Updating global topology graphs for STANLIB");

        // Idempotency check — use GraphType filter to distinguish S16 entries from S11
        // Verify both bank and account topology entries exist to guard against partial failures
        var existingBankEntries = await _graphRepo.GetByGraphTypeAsync(context.RunId, TopologyGraphType.Bank, ct);
        var existingAccountEntries = await _graphRepo.GetByGraphTypeAsync(context.RunId, TopologyGraphType.Account, ct);
        if (existingBankEntries.Any(e => e.NodeName.StartsWith("STANLIB_INSTITUTION")) && existingAccountEntries.Count > 0)
        {
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { action = "already_exists" })
            };
        }

        var entries = new List<TopologyGraphEntry>();

        // Bank topology — register STANLIB in global bank graph
        entries.Add(TopologyGraphEntry.Create(
            context.TenantId, context.RunId,
            TopologyGraphType.Bank, "STANLIB_INSTITUTION", "Institution",
            context.InstitutionId, "GLOBAL_BANK_TOPOLOGY", null));

        // Vault topology — register all vaults in global vault graph
        foreach (var (vaultKey, vaultId) in context.VaultIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Vault, $"GLOBAL_{vaultKey}", "VaultNode",
                vaultId, "GLOBAL_VAULT_TOPOLOGY", context.InstitutionId));
        }

        // Treasury topology — register treasury hierarchy
        entries.Add(TopologyGraphEntry.Create(
            context.TenantId, context.RunId,
            TopologyGraphType.Treasury, "GLOBAL_STANLIB_TREASURY", "TreasuryNode",
            context.TreasuryRootId, "GLOBAL_TREASURY_TOPOLOGY", context.InstitutionId));

        // Corridor topology — register all corridors
        foreach (var (corridorKey, corridorId) in context.CorridorIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Corridor, $"GLOBAL_{corridorKey}", "CorridorNode",
                corridorId, "GLOBAL_CORRIDOR_TOPOLOGY", context.InstitutionId));
        }

        // Liquidity topology — register all routes
        foreach (var (routeKey, routeId) in context.LiquidityRouteIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Liquidity, $"GLOBAL_{routeKey}", "LiquidityNode",
                routeId, "GLOBAL_LIQUIDITY_TOPOLOGY", context.InstitutionId));
        }

        // Account topology — register all accounts in global account graph
        foreach (var (accountKey, accountId) in context.AccountIds)
        {
            entries.Add(TopologyGraphEntry.Create(
                context.TenantId, context.RunId,
                TopologyGraphType.Account, $"GLOBAL_{accountKey}", "AccountNode",
                accountId, "GLOBAL_ACCOUNT_TOPOLOGY", context.InstitutionId));
        }

        await _graphRepo.AddRangeAsync(entries, ct);
        await _graphRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "GlobalTopologyGraphUpdated", "TopologyGraphEntry", null,
            $"STANLIB_{entries.Count}_global_topology_entries", true,
            JsonSerializer.Serialize(new { entryCount = entries.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 16 complete: {Count} global topology entries", entries.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = entries.Count,
            DetailJson = JsonSerializer.Serialize(new { entryCount = entries.Count })
        };
    }
}

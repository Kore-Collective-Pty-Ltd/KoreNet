using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 5 — Vault Topology.
/// Creates all STANLIB vault structures with capabilities.
/// </summary>
public sealed class S05_VaultTopologyExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.VaultTopology;
    public int Order => 5;

    private readonly IVaultRepository _vaultRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S05_VaultTopologyExecutor> _logger;

    public S05_VaultTopologyExecutor(
        IVaultRepository vaultRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S05_VaultTopologyExecutor> logger)
    {
        _vaultRepo = vaultRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 5: Creating vault topology for STANLIB");

        var existing = await _vaultRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing.Count > 0)
        {
            foreach (var v in existing)
                context.VaultIds[v.VaultType.ToString()] = v.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingCount = existing.Count, action = "already_exists" })
            };
        }

        var allCapabilities = new[]
        {
            VaultCapability.HierarchicalStructure,
            VaultCapability.MultiCurrencySupport,
            VaultCapability.AccountPairing,
            VaultCapability.LiquidityRouting,
            VaultCapability.TreasuryIntegration
        };

        var vaultDefs = new (StanlibVault Type, string Name)[]
        {
            (StanlibVault.ReserveVault, "STANLIB_RESERVE_VAULT"),
            (StanlibVault.TreasuryVault, "STANLIB_TREASURY_VAULT"),
            (StanlibVault.SettlementVault, "STANLIB_SETTLEMENT_VAULT"),
            (StanlibVault.CryptoVault, "STANLIB_CRYPTO_VAULT"),
            (StanlibVault.EscrowVault, "STANLIB_ESCROW_VAULT"),
        };

        var vaults = new List<VaultRecord>();
        foreach (var (vaultType, vaultName) in vaultDefs)
        {
            var vault = VaultRecord.Create(
                context.TenantId, context.InstitutionId,
                vaultType, vaultName, allCapabilities);

            vault.BindTreasury(context.TreasuryRootId);
            vault.SetSignatoryPolicy(context.SignatoryId);

            var currencies = Enum.GetValues<CurrencyCode>();
            vault.SetCurrencyBuckets(JsonSerializer.Serialize(
                currencies.Select(c => new { currency = c.ToString(), enabled = true }).ToArray()));

            vault.SetLiquidityThresholds(JsonSerializer.Serialize(new
            {
                minReserve = 100_000,
                maxExposure = 10_000_000,
                alertThreshold = 200_000
            }));

            vaults.Add(vault);
            context.VaultIds[vaultType.ToString()] = vault.Id;
        }

        await _vaultRepo.AddRangeAsync(vaults, ct);
        await _vaultRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "VaultTopologyCreated", "VaultRecord", null,
            $"STANLIB_{vaults.Count}_vaults", true,
            JsonSerializer.Serialize(new { vaultCount = vaults.Count, vaults = vaultDefs.Select(v => v.Name).ToArray() }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 5 complete: {Count} vaults created", vaults.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = vaults.Count,
            DetailJson = JsonSerializer.Serialize(new { vaultCount = vaults.Count })
        };
    }
}

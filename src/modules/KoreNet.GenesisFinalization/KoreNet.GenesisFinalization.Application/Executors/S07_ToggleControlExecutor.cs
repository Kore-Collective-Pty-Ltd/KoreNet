using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 7 — Toggle Control System.
/// Registers all operational toggles for STANLIB.
/// </summary>
public sealed class S07_ToggleControlExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.ToggleControlSystem;
    public int Order => 7;

    private readonly IToggleRepository _toggleRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S07_ToggleControlExecutor> _logger;

    public S07_ToggleControlExecutor(
        IToggleRepository toggleRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S07_ToggleControlExecutor> logger)
    {
        _toggleRepo = toggleRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 7: Registering toggle control system for STANLIB");

        var existing = await _toggleRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing.Count > 0)
        {
            foreach (var t in existing)
                context.ToggleIds[t.ToggleType.ToString()] = t.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingCount = existing.Count, action = "already_exists" })
            };
        }

        var toggleDefs = new (StanlibToggle Type, string Name, bool InitialState)[]
        {
            (StanlibToggle.OnboardingActive, "STANLIB_ONBOARDING_ACTIVE", true),
            (StanlibToggle.AccountCreation, "STANLIB_ACCOUNT_CREATION", true),
            (StanlibToggle.TreasuryActive, "STANLIB_TREASURY_ACTIVE", true),
            (StanlibToggle.VaultActive, "STANLIB_VAULT_ACTIVE", true),
            (StanlibToggle.CorridorsActive, "STANLIB_CORRIDORS_ACTIVE", true),
            (StanlibToggle.SettlementEnabled, "STANLIB_SETTLEMENT_ENABLED", true),
            (StanlibToggle.LiquidityRouting, "STANLIB_LIQUIDITY_ROUTING", true),
            (StanlibToggle.ReconEnabled, "STANLIB_RECON_ENABLED", true),
            (StanlibToggle.GoLive, "STANLIB_GO_LIVE", false), // Go-live starts disabled until final validation
        };

        var toggles = new List<ToggleRecord>();
        foreach (var (toggleType, name, initialState) in toggleDefs)
        {
            var toggle = ToggleRecord.Create(
                context.TenantId, context.InstitutionId,
                name, toggleType, initialState);

            toggle.SetDependencyGraph(JsonSerializer.Serialize(new
            {
                toggle = name,
                dependencies = toggleType == StanlibToggle.GoLive
                    ? new[] { "STANLIB_ONBOARDING_ACTIVE", "STANLIB_TREASURY_ACTIVE", "STANLIB_VAULT_ACTIVE", "STANLIB_CORRIDORS_ACTIVE" }
                    : Array.Empty<string>()
            }));

            toggle.SetApprovalPath(JsonSerializer.Serialize(new
            {
                approver = "Bryan Wayne Maiden",
                role = "Sole Institutional Signatory",
                approvalType = "SignatoryAuthorization"
            }));

            toggles.Add(toggle);
            context.ToggleIds[toggleType.ToString()] = toggle.Id;
        }

        await _toggleRepo.AddRangeAsync(toggles, ct);
        await _toggleRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "TogglesRegistered", "ToggleRecord", null,
            $"STANLIB_{toggles.Count}_toggles", true,
            JsonSerializer.Serialize(new { toggleCount = toggles.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 7 complete: {Count} toggles registered", toggles.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = toggles.Count,
            DetailJson = JsonSerializer.Serialize(new { toggleCount = toggles.Count })
        };
    }
}

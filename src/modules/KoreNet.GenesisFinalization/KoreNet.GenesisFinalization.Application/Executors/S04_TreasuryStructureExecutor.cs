using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 4 — Treasury Structure Creation.
/// Creates STANLIB_TREASURY root and sub-desks.
/// </summary>
public sealed class S04_TreasuryStructureExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.TreasuryStructureCreation;
    public int Order => 4;

    private readonly ITreasuryProfileRepository _treasuryRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S04_TreasuryStructureExecutor> _logger;

    public S04_TreasuryStructureExecutor(
        ITreasuryProfileRepository treasuryRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S04_TreasuryStructureExecutor> logger)
    {
        _treasuryRepo = treasuryRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 4: Creating treasury structure for STANLIB");

        var existingRoot = await _treasuryRepo.GetRootByInstitutionIdAsync(context.InstitutionId, ct);
        if (existingRoot is not null)
        {
            context.TreasuryRootId = existingRoot.Id;
            var existingDesks = await _treasuryRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
            foreach (var desk in existingDesks.Where(d => d.Desk.HasValue))
                context.TreasuryDeskIds[desk.Desk!.Value.ToString()] = desk.Id;

            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { rootId = existingRoot.Id, action = "already_exists" })
            };
        }

        // Create treasury root
        var root = TreasuryProfile.CreateRoot(context.TenantId, context.InstitutionId, "STANLIB_TREASURY");
        root.SetRules(JsonSerializer.Serialize(new
        {
            liquidityThresholds = new { minZar = 1_000_000, minUsd = 100_000 },
            reserveRatios = new { zarReserve = 0.15, usdReserve = 0.10 },
            exposureCaps = new { singleCounterparty = 0.25, singleCurrency = 0.40 },
            sweepInstructions = new { enabled = true, frequency = "Daily", threshold = 500_000 },
            settlementRouting = new { preferredRail = "RTGS", fallback = "SWIFT_MT103" }
        }));

        await _treasuryRepo.AddAsync(root, ct);
        await _treasuryRepo.SaveChangesAsync(ct);

        context.TreasuryRootId = root.Id;

        // Create sub-desks
        var desks = new List<TreasuryProfile>();
        foreach (var deskType in Enum.GetValues<TreasuryDesk>())
        {
            var desk = TreasuryProfile.CreateDesk(
                context.TenantId, context.InstitutionId,
                root.Id, $"STANLIB_{deskType}", deskType);

            desk.SetRules(JsonSerializer.Serialize(new { desk = deskType.ToString(), active = true }));
            desks.Add(desk);
            context.TreasuryDeskIds[deskType.ToString()] = desk.Id;
        }

        await _treasuryRepo.AddRangeAsync(desks, ct);
        await _treasuryRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "TreasuryStructureCreated", "TreasuryProfile", root.Id,
            "STANLIB_TREASURY", true,
            JsonSerializer.Serialize(new { rootId = root.Id, desks = desks.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 4 complete: Treasury root + {Count} desks", desks.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = 1 + desks.Count,
            DetailJson = JsonSerializer.Serialize(new { rootId = root.Id, deskCount = desks.Count })
        };
    }
}

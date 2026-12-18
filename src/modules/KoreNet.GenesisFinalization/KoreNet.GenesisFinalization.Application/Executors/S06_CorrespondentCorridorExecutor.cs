using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 6 — Correspondent Corridor Creation.
/// Creates STANLIB corridors to FNB, ABSA, Standard Bank, Deutsche Bank, Barclays, HSBC.
/// </summary>
public sealed class S06_CorrespondentCorridorExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.CorrespondentCorridorCreation;
    public int Order => 6;

    private readonly ICorridorRepository _corridorRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S06_CorrespondentCorridorExecutor> _logger;

    public S06_CorrespondentCorridorExecutor(
        ICorridorRepository corridorRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S06_CorrespondentCorridorExecutor> logger)
    {
        _corridorRepo = corridorRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 6: Creating correspondent corridors for STANLIB");

        var existing = await _corridorRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing.Count > 0)
        {
            foreach (var c in existing)
                context.CorridorIds[c.Correspondent.ToString()] = c.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingCount = existing.Count, action = "already_exists" })
            };
        }

        var allRails = new[]
        {
            PaymentRailType.SwiftMT103,
            PaymentRailType.SwiftMT910,
            PaymentRailType.ISO20022Pacs008,
            PaymentRailType.RTGS
        };

        var corridorDefs = new (CorrespondentInstitution Correspondent, string Name)[]
        {
            (CorrespondentInstitution.FNB, "STANLIB_FNB"),
            (CorrespondentInstitution.ABSA, "STANLIB_ABSA"),
            (CorrespondentInstitution.StandardBank, "STANLIB_STANDARD_BANK"),
            (CorrespondentInstitution.DeutscheBank, "STANLIB_DEUTSCHE_BANK"),
            (CorrespondentInstitution.Barclays, "STANLIB_BARCLAYS"),
            (CorrespondentInstitution.HSBC, "STANLIB_HSBC"),
        };

        var corridors = new List<CorridorRecord>();
        foreach (var (correspondent, name) in corridorDefs)
        {
            var corridor = CorridorRecord.Create(
                context.TenantId, context.InstitutionId,
                correspondent, name, allRails);

            corridor.SetCurrencyRoutes(JsonSerializer.Serialize(
                Enum.GetValues<CurrencyCode>().Select(c => new { currency = c.ToString(), enabled = true }).ToArray()));

            corridor.SetSettlementRules(JsonSerializer.Serialize(new
            {
                defaultRail = "RTGS",
                fallbackRail = "SWIFT_MT103",
                settlementCycle = "T+1",
                cutoffTime = "16:00 SAST"
            }));

            corridor.SetComplianceProfile(JsonSerializer.Serialize(new
            {
                sanctionsScreening = true,
                amlChecks = true,
                kycVerified = true,
                correspondent = correspondent.ToString()
            }));

            corridor.SetOperatingWindows(JsonSerializer.Serialize(new
            {
                mondayToFriday = "08:00-17:00 SAST",
                saturday = "closed",
                sunday = "closed",
                publicHolidays = "closed"
            }));

            corridors.Add(corridor);
            context.CorridorIds[correspondent.ToString()] = corridor.Id;
        }

        await _corridorRepo.AddRangeAsync(corridors, ct);
        await _corridorRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "CorridorsCreated", "CorridorRecord", null,
            $"STANLIB_{corridors.Count}_corridors", true,
            JsonSerializer.Serialize(new { corridorCount = corridors.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 6 complete: {Count} corridors created", corridors.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = corridors.Count,
            DetailJson = JsonSerializer.Serialize(new { corridorCount = corridors.Count })
        };
    }
}

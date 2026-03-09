using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 1 — Institution Registration.
/// Creates STANLIB institutional record and all correspondent institution records,
/// then registers each in all subsystems.
/// </summary>
public sealed class S01_InstitutionRegistrationExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.InstitutionRegistration;
    public int Order => 1;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S01_InstitutionRegistrationExecutor> _logger;

    public S01_InstitutionRegistrationExecutor(
        IInstitutionRepository institutionRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S01_InstitutionRegistrationExecutor> logger)
    {
        _institutionRepo = institutionRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 1: Registering STANLIB institution and correspondent institutions");

        var entitiesCreated = 0;
        Guid stanlibId;

        // Check for existing STANLIB institution (idempotent)
        var existing = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (existing is not null)
        {
            _logger.LogInformation("STANLIB institution already exists: {Id}", existing.Id);
            context.InstitutionId = existing.Id;
            stanlibId = existing.Id;

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "InstitutionAlreadyExists", "InstitutionRecord", existing.Id,
                "STANLIB", true,
                JsonSerializer.Serialize(new { institutionId = existing.Id }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);
        }

        else
        {
            // Create STANLIB institution
            var institution = InstitutionRecord.Create(
                context.TenantId,
                "STANLIB",
                "South Africa",
                InstitutionType.AssetManager);

            institution.RegisterInSystem(
                governance: true,
                treasury: true,
                vault: true,
                router: true,
                ledger: true,
                compliance: true,
                pulse: true);

            institution.SetMetadata(JsonSerializer.Serialize(new
            {
                type = "Asset Manager / Investment Institution",
                country = "South Africa",
                registeredSystems = new[]
                {
                    "KoreGovernance", "KoreTreasury", "KoreVault",
                    "KoreRouter", "KoreLedger", "KoreCompliance", "KorePulse"
                },
                registeredAt = DateTime.UtcNow
            }));

            await _institutionRepo.AddAsync(institution, ct);
            await _institutionRepo.SaveChangesAsync(ct);

            context.InstitutionId = institution.Id;
            stanlibId = institution.Id;

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "InstitutionCreated", "InstitutionRecord", institution.Id,
                "STANLIB", true,
                JsonSerializer.Serialize(new
                {
                    institutionId = institution.Id,
                    name = "STANLIB",
                    country = "South Africa",
                    type = "AssetManager"
                }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            entitiesCreated++;
        }

        // Register correspondent institutions
        var correspondents = new (string Name, string Country, InstitutionType Type)[]
        {
            ("FNB", "South Africa", InstitutionType.Bank),
            ("ABSA", "South Africa", InstitutionType.Bank),
            ("Standard Bank", "South Africa", InstitutionType.Bank),
            ("Deutsche Bank", "Germany", InstitutionType.Correspondent),
            ("Barclays", "United Kingdom", InstitutionType.Correspondent),
            ("HSBC", "United Kingdom", InstitutionType.CustodianBank),
        };

        foreach (var (name, country, type) in correspondents)
        {
            var existingCorrespondent = await _institutionRepo.GetByNameAsync(name, ct);
            if (existingCorrespondent is not null)
            {
                _logger.LogInformation("Correspondent {Name} already exists: {Id}", name, existingCorrespondent.Id);
                continue;
            }

            var correspondent = InstitutionRecord.Create(
                context.TenantId, name, country, type);

            correspondent.RegisterInSystem(
                governance: true, treasury: true, vault: false,
                router: true, ledger: true, compliance: true, pulse: true);

            correspondent.SetMetadata(JsonSerializer.Serialize(new
            {
                type = type.ToString(),
                country,
                role = "Correspondent",
                registeredSystems = new[]
                {
                    "KoreGovernance", "KoreTreasury",
                    "KoreRouter", "KoreLedger", "KoreCompliance", "KorePulse"
                },
                registeredAt = DateTime.UtcNow
            }));

            await _institutionRepo.AddAsync(correspondent, ct);
            await _institutionRepo.SaveChangesAsync(ct);

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "CorrespondentInstitutionCreated", "InstitutionRecord", correspondent.Id,
                name, true,
                JsonSerializer.Serialize(new
                {
                    institutionId = correspondent.Id,
                    name,
                    country,
                    type = type.ToString()
                }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            entitiesCreated++;
            _logger.LogInformation("Correspondent {Name} registered as {Id}", name, correspondent.Id);
        }

        _logger.LogInformation("Section 1 complete: STANLIB + {Count} correspondents registered ({Created} new)",
            correspondents.Length, entitiesCreated);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = entitiesCreated,
            DetailJson = JsonSerializer.Serialize(new
            {
                stanlibId,
                correspondentsRegistered = correspondents.Length,
                newEntities = entitiesCreated
            })
        };
    }
}

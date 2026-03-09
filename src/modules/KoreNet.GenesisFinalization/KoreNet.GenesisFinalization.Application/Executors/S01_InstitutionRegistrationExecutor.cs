using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 1 — Institution Registration.
/// Creates STANLIB institutional record and registers in all subsystems.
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
        _logger.LogInformation("Section 1: Registering STANLIB institution");

        // Check for existing institution (idempotent)
        var existing = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (existing is not null)
        {
            _logger.LogInformation("STANLIB institution already exists: {Id}", existing.Id);
            context.InstitutionId = existing.Id;

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "InstitutionAlreadyExists", "InstitutionRecord", existing.Id,
                "STANLIB", true,
                JsonSerializer.Serialize(new { institutionId = existing.Id }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Completed,
                EntitiesCreated = 0,
                EntitiesUpdated = 0,
                DetailJson = JsonSerializer.Serialize(new { institutionId = existing.Id, action = "already_exists" })
            };
        }

        // Create institution
        var institution = InstitutionRecord.Create(
            context.TenantId,
            "STANLIB",
            "South Africa",
            InstitutionType.AssetManager);

        // Register in all subsystems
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

        // Audit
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

        _logger.LogInformation("Section 1 complete: STANLIB registered as {Id}", institution.Id);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = 1,
            DetailJson = JsonSerializer.Serialize(new { institutionId = institution.Id, name = "STANLIB" })
        };
    }
}

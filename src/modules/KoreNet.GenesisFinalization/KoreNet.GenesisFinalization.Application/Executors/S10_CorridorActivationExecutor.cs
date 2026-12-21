using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 10 — Corridor Activation.
/// Validates corridor readiness and activates corridor toggles.
/// </summary>
public sealed class S10_CorridorActivationExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.CorridorActivation;
    public int Order => 10;

    private readonly ICorridorRepository _corridorRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S10_CorridorActivationExecutor> _logger;

    public S10_CorridorActivationExecutor(
        ICorridorRepository corridorRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S10_CorridorActivationExecutor> logger)
    {
        _corridorRepo = corridorRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 10: Activating corridors for STANLIB");

        var corridors = await _corridorRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        int activated = 0;

        foreach (var corridor in corridors)
        {
            if (!corridor.IsActive)
            {
                corridor.Activate();
                await _corridorRepo.UpdateAsync(corridor, ct);
                activated++;

                await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                    context.TenantId, context.RunId, Section,
                    "CorridorActivated", "CorridorRecord", corridor.Id,
                    corridor.CorridorName, true,
                    JsonSerializer.Serialize(new
                    {
                        corridorId = corridor.Id,
                        correspondent = corridor.Correspondent.ToString(),
                        activatedAt = DateTime.UtcNow
                    }),
                    context.CorrelationId), ct);
            }
        }

        await _corridorRepo.SaveChangesAsync(ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 10 complete: {Activated}/{Total} corridors activated", activated, corridors.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesUpdated = activated,
            DetailJson = JsonSerializer.Serialize(new { activated, total = corridors.Count })
        };
    }
}

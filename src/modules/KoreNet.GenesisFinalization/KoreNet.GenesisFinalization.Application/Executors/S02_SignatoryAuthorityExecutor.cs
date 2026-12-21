using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 2 — Signatory Authority.
/// Registers Bryan Wayne Maiden as sole institutional signatory.
/// </summary>
public sealed class S02_SignatoryAuthorityExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.SignatoryAuthority;
    public int Order => 2;

    private readonly ISignatoryRepository _signatoryRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S02_SignatoryAuthorityExecutor> _logger;

    public S02_SignatoryAuthorityExecutor(
        ISignatoryRepository signatoryRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S02_SignatoryAuthorityExecutor> logger)
    {
        _signatoryRepo = signatoryRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 2: Registering signatory authority for STANLIB");

        // Idempotent check
        var existing = await _signatoryRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing is not null)
        {
            context.SignatoryId = existing.Id;
            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Completed,
                EntitiesCreated = 0,
                DetailJson = JsonSerializer.Serialize(new { signatoryId = existing.Id, action = "already_exists" })
            };
        }

        var authorityScopes = new[]
        {
            AuthorityScope.TreasuryOperations,
            AuthorityScope.VaultAuthorization,
            AuthorityScope.CorridorActivation,
            AuthorityScope.SettlementApproval,
            AuthorityScope.LiquidityRouting
        };

        var signatory = SignatoryRecord.Create(
            context.TenantId,
            context.InstitutionId,
            "Bryan Wayne Maiden",
            "Sole Institutional Signatory",
            isSoleSignatory: true,
            authorityScopes);

        signatory.SetMandate("STANLIB-MANDATE-001");
        signatory.SetSpecimenSignature("STANLIB-SIGNATURE-001");

        await _signatoryRepo.AddAsync(signatory, ct);
        await _signatoryRepo.SaveChangesAsync(ct);

        context.SignatoryId = signatory.Id;

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "SignatoryRegistered", "SignatoryRecord", signatory.Id,
            "Bryan Wayne Maiden", true,
            JsonSerializer.Serialize(new
            {
                signatoryId = signatory.Id,
                name = "Bryan Wayne Maiden",
                role = "Sole Institutional Signatory",
                scopes = authorityScopes.Select(s => s.ToString()).ToArray()
            }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 2 complete: Signatory {Id} registered", signatory.Id);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = 1,
            DetailJson = JsonSerializer.Serialize(new { signatoryId = signatory.Id, name = "Bryan Wayne Maiden" })
        };
    }
}

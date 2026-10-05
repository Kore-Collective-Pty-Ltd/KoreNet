using System.Data;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

public sealed class UniversalBankerService(OnboardingDbContext db, AuditFabric audit) : IScopedService
{
    public async Task<BankerAuthorityDecision> EvaluateAsync(BankerOperation operation,
        BankerControlDecision? trustedControls, DateTime now, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(operation.TenantId) || string.IsNullOrWhiteSpace(operation.KoreId) ||
            string.IsNullOrWhiteSpace(operation.CorrelationId) || operation.CorrelationId.Length > 64)
            throw new ArgumentException("Tenant, KoreID and a correlation ID of at most 64 characters are required.");

        var strategy = db.Database.CreateExecutionStrategy();
        return await strategy.ExecuteAsync(async () =>
        {
            await using var transaction = db.Database.IsRelational()
                ? await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken) : null;
            var credentials = await db.Set<UniversalBankerCredential>().AsNoTracking()
                .Where(record => record.TenantId == operation.TenantId && record.KoreId == operation.KoreId &&
                    record.Status == "Certified" && record.ValidFrom <= now && record.ExpiresAt > now)
                .OrderBy(record => record.Id).ToListAsync(cancellationToken);
            var licence = await db.Set<UniversalBankerLicence>().AsNoTracking()
                .SingleOrDefaultAsync(record => record.TenantId == operation.TenantId && record.KoreId == operation.KoreId,
                    cancellationToken);
            var mandates = await db.Set<UniversalBankerMandate>().AsNoTracking()
                .Where(record => record.TenantId == operation.TenantId && record.KoreId == operation.KoreId &&
                    record.InstitutionRef == operation.InstitutionRef && record.Jurisdiction == operation.Jurisdiction &&
                    record.Role == operation.Role && record.MissionId == operation.MissionId && record.Status == "Active" &&
                    record.StartsAt <= now && record.ExpiresAt > now)
                .OrderBy(record => record.Id).ToListAsync(cancellationToken);
            var acceptance = await db.Set<UniversalBankerInstitutionAcceptance>().AsNoTracking()
                .SingleOrDefaultAsync(record => record.TenantId == operation.TenantId && record.KoreId == operation.KoreId &&
                    record.InstitutionRef == operation.InstitutionRef, cancellationToken);
            var mission = operation.MissionId is null ? null : await db.Set<UniversalBankerMission>().AsNoTracking()
                .SingleOrDefaultAsync(record => record.Id == operation.MissionId && record.TenantId == operation.TenantId,
                    cancellationToken);

            BankerAuthorityDecision? decision = null;
            foreach (var credential in credentials.Cast<UniversalBankerCredential?>().DefaultIfEmpty(null))
            {
                var competency = credential is null ? null : await db.Set<UniversalBankerCompetency>().AsNoTracking()
                    .SingleOrDefaultAsync(record => record.CredentialId == credential.Id && record.Endorsement == operation.Endorsement,
                        cancellationToken);
                foreach (var mandate in mandates.Cast<UniversalBankerMandate?>().DefaultIfEmpty(null))
                {
                    var scopes = mandate is null ? [] : await db.Set<UniversalBankerMandateScope>().AsNoTracking()
                        .Where(record => record.MandateId == mandate.Id).ToListAsync(cancellationToken);
                    var snapshot = new BankerAuthoritySnapshot(credential, licence, competency, mandate, scopes, acceptance, mission);
                    decision = new UniversalBankerAuthorityEngine().Evaluate(operation, snapshot, trustedControls, now);
                    if (decision.Allowed) break;
                }
                if (decision?.Allowed == true) break;
            }

            var result = decision!;
            var payload = JsonSerializer.Serialize(new
            {
                eventType = "banker.authority.evaluated", operation.CorrelationId,
                causationId = operation.CorrelationId, timestampUtc = now,
                operation.TenantId, operation.KoreId, operation.InstitutionRef,
                operation.Jurisdiction, operation.MissionId, operation.System, operation.Action,
                result.Allowed, result.Denials, controlEvidence = trustedControls?.EvidenceRef
            });
            await audit.LogAsync("BankerAuthorityEvaluated", operation.KoreId, operation.CorrelationId,
                tenantId: operation.TenantId, entityRef: operation.InstitutionRef,
                newState: result.Allowed ? "Allowed" : "Denied", detailJson: payload, ct: cancellationToken);
            db.LifecycleEvents.Add(new LifecycleEventEntity
            {
                EventType = "banker.authority.evaluated", TenantId = operation.TenantId,
                CorrelationId = operation.CorrelationId, PayloadJson = payload, OccurredAt = now
            });
            await db.SaveChangesAsync(cancellationToken);
            if (transaction is not null) await transaction.CommitAsync(cancellationToken);
            return result;
        });
    }
}
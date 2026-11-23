using System.Data;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

public sealed record BankerMonitoringFinding(string Code, string EntityType, Guid EntityId,
    string Severity, string InstitutionRef, Guid? MissionId);

public sealed record BankerMonitoringSnapshot(string TenantId, string CorrelationId,
    DateTime TimestampUtc, IReadOnlyList<BankerMonitoringFinding> Findings,
    IReadOnlyList<string> RequestedTargets, string DeliveryState, string EvidenceHash);

public sealed class UniversalBankerMonitoringService(OnboardingDbContext db, AuditFabric audit) : IScopedService
{
    public static readonly IReadOnlySet<string> GlobalAuditTargets = new HashSet<string>(StringComparer.Ordinal)
    {
        "omegaprime", "apex-elite", "omegafinal", "koreaudit", "scribe", "korechain", "applicationinsights"
    };

    public async Task<BankerMonitoringSnapshot> RecordAsync(string tenantId, string actor,
        string correlationId, DateTime now, IReadOnlyList<string> requestedTargets,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(tenantId) || tenantId.Length > 64 ||
            string.IsNullOrWhiteSpace(actor) || actor.Length > 256 ||
            string.IsNullOrWhiteSpace(correlationId) || correlationId.Length > 64 || now.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Tenant, actor, bounded correlation ID and UTC observation time are required.");
        if (requestedTargets.Count == 0 || requestedTargets.Any(target => !GlobalAuditTargets.Contains(target)) ||
            requestedTargets.Distinct(StringComparer.Ordinal).Count() != requestedTargets.Count)
            throw new ArgumentException("Select distinct targets from the existing global-audit trunk.", nameof(requestedTargets));

        var targets = requestedTargets.Order(StringComparer.Ordinal).ToArray();
        var auditChain = $"banker-monitor:{new DsmHasher().HashObject(tenantId)[..32]}";
        var strategy = db.Database.CreateExecutionStrategy();
        return await strategy.ExecuteAsync(async () =>
        {
            await using var transaction = db.Database.IsRelational()
                ? await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken) : null;
            var credentials = await db.Set<UniversalBankerCredential>().AsNoTracking()
                .Where(record => record.TenantId == tenantId).ToListAsync(cancellationToken);
            var licences = await db.Set<UniversalBankerLicence>().AsNoTracking()
                .Where(record => record.TenantId == tenantId).ToListAsync(cancellationToken);
            var missions = await db.Set<UniversalBankerMission>().AsNoTracking()
                .Where(record => record.TenantId == tenantId).ToListAsync(cancellationToken);
            var mandates = await db.Set<UniversalBankerMandate>().AsNoTracking()
                .Where(record => record.TenantId == tenantId && record.Status == "Active").ToListAsync(cancellationToken);
            var acceptances = await db.Set<UniversalBankerInstitutionAcceptance>().AsNoTracking()
                .Where(record => record.TenantId == tenantId).ToListAsync(cancellationToken);
            var findings = new List<BankerMonitoringFinding>();

            foreach (var credential in credentials.Where(record => record.Status == "Certified" &&
                (!Current(record.ValidFrom, record.ExpiresAt, now) || string.IsNullOrWhiteSpace(record.AssessmentEvidenceRef))))
                findings.Add(new("CERTIFICATION_NOT_CURRENT", "Credential", credential.Id, "HIGH", "", null));
            foreach (var licence in licences.Where(record => record.Status == "Active" &&
                (!Current(record.ValidFrom, record.ExpiresAt, now) || string.IsNullOrWhiteSpace(record.RevalidationEvidenceRef))))
                findings.Add(new("LICENCE_NOT_CURRENT", "Licence", licence.Id, "HIGH", "", null));
            foreach (var mission in missions.Where(record => OperationalMission(record.State) &&
                (!Current(record.StartsAt, record.ExpiresAt, now) || string.IsNullOrWhiteSpace(record.ApprovalEvidenceRef))))
                findings.Add(new("MISSION_NOT_CURRENT", "Mission", mission.Id, "HIGH", "", mission.Id));

            foreach (var mandate in mandates)
            {
                void Add(string code) => findings.Add(new(code, "Mandate", mandate.Id, "CRITICAL",
                    mandate.InstitutionRef, mandate.MissionId));
                if (!Current(mandate.StartsAt, mandate.ExpiresAt, now) || string.IsNullOrWhiteSpace(mandate.ApprovalEvidenceRef))
                    Add("ACTIVE_MANDATE_NOT_CURRENT");
                if (!licences.Any(record => record.KoreId == mandate.KoreId && record.Status == "Active" &&
                    Current(record.ValidFrom, record.ExpiresAt, now) && !string.IsNullOrWhiteSpace(record.RevalidationEvidenceRef)))
                    Add("ACTIVE_MANDATE_WITHOUT_ACTIVE_LICENCE");
                var currentCredentials = credentials.Where(record => record.KoreId == mandate.KoreId &&
                    record.Status == "Certified" && record.Designation is "KCUB" or "IKUB" or "KCUB-TL" &&
                    Current(record.ValidFrom, record.ExpiresAt, now) && !string.IsNullOrWhiteSpace(record.AssessmentEvidenceRef)).ToArray();
                if (currentCredentials.Length == 0) Add("ACTIVE_MANDATE_WITHOUT_CERTIFICATION");
                if (!currentCredentials.Any(record => record.Designation == "KCUB") && currentCredentials.Length > 0)
                {
                    if (mandate.MissionId is null) Add("CROSS_BANK_MANDATE_WITHOUT_MISSION");
                    if (!acceptances.Any(record => record.KoreId == mandate.KoreId &&
                        record.InstitutionRef == mandate.InstitutionRef && record.Status is "Approved" or "Temporary" &&
                        Current(record.StartsAt, record.ExpiresAt, now) && !string.IsNullOrWhiteSpace(record.ApprovalEvidenceRef)))
                        Add("CROSS_BANK_MANDATE_WITHOUT_ACCEPTANCE");
                }
                if (mandate.MissionId is not null && !missions.Any(record => record.Id == mandate.MissionId &&
                    OperationalMission(record.State) && Current(record.StartsAt, record.ExpiresAt, now) &&
                    !string.IsNullOrWhiteSpace(record.ApprovalEvidenceRef)))
                    Add("ACTIVE_MANDATE_WITHOUT_ACTIVE_MISSION");
            }

            var orderedFindings = findings.OrderBy(finding => finding.EntityType, StringComparer.Ordinal)
                .ThenBy(finding => finding.EntityId).ThenBy(finding => finding.Code, StringComparer.Ordinal).ToArray();
            var payload = JsonSerializer.Serialize(new
            {
                eventType = "banker.monitoring.snapshot", source = "universal-onboarding",
                tenantId, actor, correlationId, causationId = correlationId, timestampUtc = now,
                severity = orderedFindings.Any(finding => finding.Severity == "CRITICAL") ? "CRITICAL" :
                    orderedFindings.Length > 0 ? "HIGH" : "LOW",
                findings = orderedFindings, requestedTargets = targets,
                routingContract = "config/fleet/ecosystem-fanout.v1.yaml",
                trunk = "global-audit", requestedAuditTopic = "korenet-global-audit-events",
                deliveryState = "PENDING", authorityGranted = false, enforcementChanged = false
            }, new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var hash = new DsmHasher().HashJson(payload);
            await audit.LogAsync("BankerMonitoringRecorded", actor, correlationId,
                onboardingId: auditChain, tenantId: tenantId,
                entityRef: "banker-monitoring", newState: orderedFindings.Length == 0 ? "NO_FINDINGS" : "FINDINGS",
                dsmHash: hash, detailJson: payload, ct: cancellationToken);
            db.LifecycleEvents.Add(new LifecycleEventEntity
            {
                EventType = "banker.monitoring.snapshot", TenantId = tenantId,
                OnboardingId = auditChain, CorrelationId = correlationId,
                PayloadJson = payload, OccurredAt = now
            });
            await db.SaveChangesAsync(cancellationToken);
            if (transaction is not null) await transaction.CommitAsync(cancellationToken);
            return new BankerMonitoringSnapshot(tenantId, correlationId, now, orderedFindings, targets, "PENDING", hash);
        });
    }

    private static bool Current(DateTime start, DateTime end, DateTime now) =>
        start.Kind == DateTimeKind.Utc && end.Kind == DateTimeKind.Utc && start <= now && now < end;

    private static bool OperationalMission(string state) => state is "Active" or "Contained" or "Recovery" or "Monitoring";
}
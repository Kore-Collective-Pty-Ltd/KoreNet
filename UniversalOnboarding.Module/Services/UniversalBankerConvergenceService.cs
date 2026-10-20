using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

public sealed record BankerTargetReceipt(string TenantId, long EventId, string Target,
    string EvidenceHash, DateTime ReceivedAtUtc, DateTime ExpiresAtUtc,
    string EvidenceRef, bool IntegrityVerified);

public sealed record BankerTargetConvergence(string Target, string State, string? EvidenceRef);

public sealed record BankerConvergenceReport(long EventId, string TenantId, string CorrelationId,
    string AuditIntegrity, string BrokerDelivery, IReadOnlyList<BankerTargetConvergence> Targets,
    IReadOnlyList<string> Blockers);

public sealed class UniversalBankerConvergenceService(OnboardingDbContext db) : IScopedService
{
    public async Task<BankerConvergenceReport> InspectAsync(string tenantId, long eventId,
        IReadOnlyList<BankerTargetReceipt> verifiedReceipts, DateTime now,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(tenantId) || eventId <= 0 || now.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Tenant, event identity and UTC observation time are required.");
        var evt = await db.LifecycleEvents.AsNoTracking().SingleOrDefaultAsync(record =>
            record.Id == eventId && record.TenantId == tenantId && record.EventType == "banker.monitoring.snapshot",
            cancellationToken) ?? throw new KeyNotFoundException("Banker snapshot not found in this tenant.");
        var blockers = new List<string>();
        var hash = new DsmHasher().HashJson(evt.PayloadJson);
        var audits = await db.AuditEvents.AsNoTracking().Where(record => record.TenantId == tenantId &&
            record.CorrelationId == evt.CorrelationId && record.Action == "BankerMonitoringRecorded" &&
            record.OnboardingId == evt.OnboardingId).ToListAsync(cancellationToken);
        var validAudit = audits.Any(record => record.DsmHash == hash && record.DetailJson == evt.PayloadJson &&
            record.EventHash == new DsmHasher().HashObject(new
            {
                OccurredAt = DateTime.SpecifyKind(record.OccurredAt, DateTimeKind.Utc),
                record.Actor, record.Action, record.OnboardingId, record.CorrelationId,
                record.PreviousState, record.NewState, record.DsmHash, record.PreviousEventHash
            }));
        if (!validAudit) blockers.Add("AUDIT_PAYLOAD_INTEGRITY_FAILED");
        using var payload = JsonDocument.Parse(evt.PayloadJson);
        var root = payload.RootElement;
        var targets = root.GetProperty("requestedTargets").EnumerateArray().Select(value => value.GetString()!).ToArray();
        if (root.GetProperty("tenantId").GetString() != tenantId ||
            root.GetProperty("correlationId").GetString() != evt.CorrelationId ||
            root.GetProperty("eventType").GetString() != evt.EventType ||
            targets.Length == 0 || targets.Distinct(StringComparer.Ordinal).Count() != targets.Length ||
            targets.Any(target => !UniversalBankerMonitoringService.GlobalAuditTargets.Contains(target)))
        {
            blockers.Add("SNAPSHOT_ROUTE_OR_IDENTITY_INVALID");
            validAudit = false;
        }
        var deliveries = await db.Set<EventDeliveryEntity>().AsNoTracking()
            .Where(record => record.EventId == eventId).ToListAsync(cancellationToken);
        var sent = deliveries.Any(record => record.Outcome == "SENT" && record.Transport == "servicebus" &&
            !string.IsNullOrWhiteSpace(record.MessageId) && !string.IsNullOrWhiteSpace(record.Destination));
        var brokerState = sent ? "SENT" : deliveries.Any(record => record.Outcome == "FAILED") ? "FAILED" :
            deliveries.Any(record => record.Outcome == "JOURNALED") ? "JOURNALED" : "UNOBSERVED";
        if (!sent) blockers.Add("BROKER_DELIVERY_NOT_PROVEN");
        var targetStates = targets.Select(target =>
        {
            var matches = verifiedReceipts.Where(receipt => receipt.TenantId == tenantId && receipt.EventId == eventId &&
                receipt.Target == target && receipt.EvidenceHash == hash && receipt.IntegrityVerified &&
                receipt.ReceivedAtUtc.Kind == DateTimeKind.Utc && receipt.ExpiresAtUtc.Kind == DateTimeKind.Utc &&
                receipt.ReceivedAtUtc >= evt.OccurredAt && receipt.ReceivedAtUtc <= now && now < receipt.ExpiresAtUtc &&
                !string.IsNullOrWhiteSpace(receipt.EvidenceRef)).ToArray();
            var acknowledged = validAudit && sent && matches.Length == 1;
            if (!acknowledged) blockers.Add($"TARGET_ACKNOWLEDGEMENT_REQUIRED:{target}");
            return new BankerTargetConvergence(target, acknowledged ? "ACKNOWLEDGED" : "UNVERIFIED",
                acknowledged ? matches[0].EvidenceRef : null);
        }).ToArray();
        if (root.GetProperty("findings").GetArrayLength() > 0) blockers.Add("AUTHORITY_FINDINGS_UNRESOLVED");
        return new BankerConvergenceReport(eventId, tenantId, evt.CorrelationId,
            validAudit ? "MATCHED" : "FAILED", brokerState, targetStates, blockers);
    }
}
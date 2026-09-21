using KoreNet.Common.Krpt;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public sealed class KrptSystemStartAuditSink : IKrptSystemStartAuditSink
{
    private readonly IEventPublisher _publisher;
    private readonly ITeamsNotificationService _teams;
    private readonly string _channel;

    public KrptSystemStartAuditSink(IEventPublisher publisher, ITeamsNotificationService teams, string teamsChannelId)
    {
        if (string.IsNullOrWhiteSpace(teamsChannelId) || teamsChannelId.Length > 256 || teamsChannelId.Any(char.IsControl))
            throw new ArgumentException("A configured START operations Teams channel is required.", nameof(teamsChannelId));
        _publisher = publisher;
        _teams = teams;
        _channel = teamsChannelId;
    }

    public async Task PublishAsync(KrptSystemStartAudit audit, CancellationToken ct)
    {
        var failed = audit.EventType == "krpt.system.start.failed";
        var publicationFailed = false;
        try
        {
            await _publisher.PublishAsync(failed ? "korenet-infrastructure-errors" : "sentinel-events", new
            {
                eventType = audit.EventType, correlationId = audit.CorrelationId, causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc, source = "krpt-system-start", severity = audit.Severity,
                triggerId = audit.TriggerId, krptId = audit.KrptId, idempotencyKey = audit.IdempotencyKey,
                tenantId = audit.TenantId, sourceSystem = audit.SourceSystem, sourceEventId = audit.SourceEventId,
                entityId = audit.EntityId, observedAtUtc = audit.ObservedAtUtc, status = audit.Status,
            }, ct).WaitAsync(ct);
        }
        catch (Exception)
        {
            publicationFailed = true;
        }
        if (failed || publicationFailed)
        {
            using var notificationDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            var sent = await _teams.SendAlertAsync(new TeamsAlert(_channel, "KRPT_SYSTEM_START", "HIGH",
                "KRPT host startup audit requires attention", publicationFailed ? "AUDIT_ACCEPTANCE_UNKNOWN" : audit.Status,
                "krpt-system-start", audit.TimestampUtc.UtcDateTime,
                new Dictionary<string, string> { ["correlationId"] = audit.CorrelationId, ["triggerId"] = audit.TriggerId }))
                .WaitAsync(notificationDeadline.Token);
            if (!sent) throw new InvalidOperationException("START Teams notification acceptance is unresolved.");
        }
        ct.ThrowIfCancellationRequested();
        if (publicationFailed) throw new InvalidOperationException("START audit publication acceptance is unresolved.");
    }
}
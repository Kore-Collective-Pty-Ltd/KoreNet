using KoreNet.Common.Krpt;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public sealed class KrptConfigLoadedAuditSink(
    IEventPublisher publisher,
    ITeamsNotificationService teams,
    IConfiguration configuration,
    ILogger<KrptConfigLoadedAuditSink> logger) : IKrptConfigLoadedAuditSink
{
    public async Task PublishAsync(KrptConfigLoadedAudit audit, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var channel = configuration["Krpt:ConfigLoaded:TeamsChannelId"];
        if (string.IsNullOrWhiteSpace(channel))
        {
            logger.LogError("{eventType} {correlationId} {causationId} {timestampUtc} {source} {severity}",
                "krpt.config.loaded.routing.missing", audit.CorrelationId, audit.CausationId,
                audit.TimestampUtc, KrptConfigLoadedControl.Source, "HIGH");
            throw new InvalidOperationException("Krpt:ConfigLoaded:TeamsChannelId is required.");
        }

        var failed = audit.EventType == "krpt.config.loaded.failed";
        var publicationFailed = false;
        var payload = new
        {
            eventType = audit.EventType, status = audit.Status, triggerId = audit.TriggerId,
            tenantId = audit.TenantId, correlationId = audit.CorrelationId, causationId = audit.CausationId,
            sourceEventId = audit.SourceEventId, timestampUtc = audit.TimestampUtc,
            source = audit.Source, severity = audit.Severity, schemaVersion = audit.SchemaVersion,
            triggerCount = audit.TriggerCount, traceId = audit.TraceId, contentSha256 = audit.ContentSha256,
        };
        logger.Log(failed ? LogLevel.Error : LogLevel.Information,
            "{eventType} {status} {correlationId} {causationId} {timestampUtc} {source} {severity}",
            audit.EventType, audit.Status, audit.CorrelationId, audit.CausationId,
            audit.TimestampUtc, audit.Source, audit.Severity);
        try
        {
            await publisher.PublishAsync(failed ? "korenet-infrastructure-errors" : "sentinel-events", payload, ct)
                .WaitAsync(ct);
        }
        catch (Exception)
        {
            publicationFailed = true;
            logger.LogError("{eventType} {correlationId} {causationId} {timestampUtc} {source} {severity}",
                "krpt.config.loaded.publication.failed", audit.CorrelationId, audit.CausationId,
                audit.TimestampUtc, audit.Source, "HIGH");
        }

        if (failed || publicationFailed)
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                var sent = await teams.SendAlertAsync(new TeamsAlert(channel, "KRPT_CONFIG_LOADED", "HIGH",
                    "KRPT canonical catalog load requires attention",
                    publicationFailed ? "AUDIT_DELIVERY_UNCONFIRMED" : audit.Status,
                    KrptConfigLoadedControl.Source, audit.TimestampUtc.UtcDateTime,
                    new Dictionary<string, string>
                    {
                        ["correlationId"] = audit.CorrelationId,
                        ["causationId"] = audit.CausationId ?? string.Empty,
                        ["sourceEventId"] = audit.SourceEventId,
                        ["triggerId"] = audit.TriggerId,
                    })).WaitAsync(deadline.Token);
                if (!sent) throw new InvalidOperationException("Teams rejected the catalog load alert.");
            }
            catch (Exception)
            {
                logger.LogError("{eventType} {correlationId} {causationId} {timestampUtc} {source} {severity}",
                    "krpt.config.loaded.alert.failed", audit.CorrelationId, audit.CausationId,
                    audit.TimestampUtc, audit.Source, "HIGH");
                throw new InvalidOperationException("Canonical catalog load alert delivery is unconfirmed.");
            }
        }

        ct.ThrowIfCancellationRequested();
        if (publicationFailed)
            throw new InvalidOperationException("Canonical catalog audit delivery is unconfirmed.");
    }
}
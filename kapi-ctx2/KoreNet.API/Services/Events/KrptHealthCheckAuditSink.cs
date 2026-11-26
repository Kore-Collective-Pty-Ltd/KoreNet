using KoreNet.Common.Krpt;
using Microsoft.Extensions.Configuration;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public sealed class KrptHealthCheckAuditSink(
    IEventPublisher publisher,
    ITeamsNotificationService teams,
    IConfiguration configuration) : IKrptHealthCheckAuditSink
{
    public async Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var channel = configuration["Krpt:HealthCheck:TeamsChannelId"];
        if (string.IsNullOrWhiteSpace(channel))
            throw new InvalidOperationException("Krpt:HealthCheck:TeamsChannelId is required for health-check audit delivery.");
        var failed = audit.EventType.EndsWith(".failed", StringComparison.Ordinal);
        Exception? publicationFailure = null;
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(failed ? "korenet-infrastructure-errors" : "sentinel-events", new
            {
                eventType = audit.EventType, correlationId = audit.CorrelationId, causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc, source = "krpt-system-healthcheck", severity = failed ? "HIGH" : "INFO",
                triggerId = audit.TriggerId, status = audit.Status,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            publicationFailure = error;
        }
        ct.ThrowIfCancellationRequested();
        if (failed || publicationFailure is not null)
        {
            bool sent;
            try
            {
                sent = await teams.SendAlertAsync(new TeamsAlert(channel, "KRPT_HEALTHCHECK", "HIGH",
                    "KRPT host health check requires attention", publicationFailure is null ? audit.Status : "AUDIT_PUBLICATION_FAILED",
                    "krpt-system-healthcheck", audit.TimestampUtc.UtcDateTime,
                    new Dictionary<string, string> { ["correlationId"] = audit.CorrelationId, ["triggerId"] = audit.TriggerId }))
                    .WaitAsync(ct);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw new OperationCanceledException(ct);
            }
            if (!sent) throw new InvalidOperationException("KRPT health-check Teams alert delivery failed.");
        }
        if (publicationFailure is not null)
            throw new InvalidOperationException("KRPT health-check audit publication failed.");
    }
}
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public sealed class KrptUetrAuditSink(
    IEventPublisher publisher,
    ITeamsNotificationService teams,
    IConfiguration configuration,
    ILogger<KrptUetrAuditSink> logger) : IKrptUetrAuditSink
{
    public async Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await PublishCoreAsync(audit, timeout.Token).WaitAsync(timeout.Token);
            timeout.Token.ThrowIfCancellationRequested();
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("UETR audit delivery cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(timeout.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("UETR comparison audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("UETR comparison audit or alert delivery failed.");
        }
        ct.ThrowIfCancellationRequested();
    }

    private async Task PublishCoreAsync(KrptUetrAudit audit, CancellationToken ct)
    {
        var channel = configuration["Krpt:Uetr:TeamsChannelId"];
        var loggingFailed = !TryLog(() => logger.LogInformation("{KrptUetrAudit}", System.Text.Json.JsonSerializer.Serialize(audit)));
        var failed = audit.EventType.EndsWith(".failed", StringComparison.Ordinal) || audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var publicationFailed = false;
        var notificationFailed = false;
        var payload = new
        {
            eventType = audit.EventType, correlationId = audit.CorrelationId, causationId = audit.CausationId,
            timestampUtc = audit.TimestampUtc, source = "krpt-uetr-comparison", triggerId = audit.TriggerId,
            severity = failed ? "HIGH" : "INFO", status = audit.Status, settlementVerified = false,
        };
        if (string.IsNullOrWhiteSpace(channel))
        {
            await PublishBusAsync("korenet-infrastructure-errors", new
            {
                eventType = "krpt.uetr.failed", correlationId = audit.CorrelationId, causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc, source = "krpt-uetr-comparison", severity = "HIGH",
                triggerId = audit.TriggerId,
                status = loggingFailed ? "LOGGING_FAILED" : "TEAMS_CHANNEL_UNCONFIGURED", loggingFailed,
                notificationFailed = true,
            }, ct);
            throw new InvalidOperationException("Krpt:Uetr:TeamsChannelId is required; Teams delivery unavailable.");
        }
        try
        {
            await PublishBusAsync(failed ? "korenet-payment-errors" : "sentinel-events", payload, ct);
        }
        catch (Exception) when (!ct.IsCancellationRequested)
        {
            publicationFailed = true;
            loggingFailed |= !TryLog(() => logger.LogError("KRPT audit publication failed; correlationId={CorrelationId}; source={Source}; severity=HIGH; timestampUtc={TimestampUtc}",
                audit.CorrelationId, "krpt-uetr-comparison", audit.TimestampUtc));
        }
        if (loggingFailed)
        {
            try
            {
                await PublishBusAsync("korenet-infrastructure-errors", new
                {
                    eventType = "krpt.uetr.audit.failed", correlationId = audit.CorrelationId, causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc, source = "krpt-uetr-comparison", triggerId = audit.TriggerId,
                    severity = "HIGH", status = "LOGGING_FAILED", settlementVerified = false,
                }, ct);
            }
            catch (Exception) when (!ct.IsCancellationRequested)
            {
                publicationFailed = true;
            }
        }
        if (failed || publicationFailed || loggingFailed)
        {
            try
            {
                ct.ThrowIfCancellationRequested();
                notificationFailed = !await teams.SendAlertAsync(new TeamsAlert(channel, "KRPT_UETR_COMPARISON", "HIGH",
                    "UETR comparison requires attention", loggingFailed ? "LOGGING_FAILED" : publicationFailed ? "AUDIT_PUBLICATION_FAILED" : audit.Status,
                    "krpt-uetr-comparison", audit.TimestampUtc.UtcDateTime,
                    new Dictionary<string, string> { ["correlationId"] = audit.CorrelationId, ["triggerId"] = audit.TriggerId }))
                    .WaitAsync(ct);
                ct.ThrowIfCancellationRequested();
            }
            catch (Exception) when (!ct.IsCancellationRequested)
            {
                notificationFailed = true;
            }
        }
        if (publicationFailed || notificationFailed || loggingFailed)
        {
            loggingFailed |= !TryLog(() => logger.LogError("KRPT UETR audit delivery failed; correlationId={CorrelationId}; source={Source}; severity=HIGH; timestampUtc={TimestampUtc}",
                audit.CorrelationId, "krpt-uetr-comparison", audit.TimestampUtc));
            var failure = new
            {
                eventType = "krpt.uetr.audit.failed", correlationId = audit.CorrelationId, causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc, source = "krpt-uetr-comparison", severity = "HIGH",
                triggerId = audit.TriggerId,
                status = loggingFailed ? "LOGGING_FAILED" : "AUDIT_DELIVERY_FAILED", publicationFailed, notificationFailed, loggingFailed,
            };
            try
            {
                await PublishBusAsync("korenet-infrastructure-errors", failure, ct);
            }
            catch (Exception) when (!ct.IsCancellationRequested)
            {
                throw new InvalidOperationException("UETR comparison terminal audit delivery failed.");
            }
            throw new InvalidOperationException("UETR comparison audit or alert delivery failed.");
        }
    }

    private async Task PublishBusAsync(string topic, object payload, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        await publisher.PublishAsync(topic, payload, ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
    }

    private static bool TryLog(Action write)
    {
        try
        {
            write();
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
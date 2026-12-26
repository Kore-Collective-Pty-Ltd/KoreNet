using System.Text.Json;
using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public static class BankObservationRegistration
{
    public static IServiceCollection AddBankObservationCollection(IServiceCollection services, IConfiguration configuration)
    {
        KoreReconcile.Services.ServiceCollectionExtensions.AddKoreReconcileConnectors(services, configuration);
        services.Configure<BankObservationEntitlementOptions>(configuration.GetSection("BankObservations:Entitlements"));
        services.AddSingleton<IBankObservationEntitlements, ConfiguredBankObservationEntitlements>();
        services.AddScoped<IBankObservationAuditSink>(provider => new BankObservationAuditSink(
            provider.GetRequiredService<ServiceBusEventPublisher>(),
            provider.GetRequiredService<ITeamsNotificationService>(),
            configuration,
            provider.GetRequiredService<ILogger<BankObservationAuditSink>>()));
        services.AddScoped<BankObservationCollector>();
        return services;
    }
}

public sealed class BankObservationAuditSink(
    IEventPublisher publisher, ITeamsNotificationService teams, IConfiguration configuration,
    ILogger<BankObservationAuditSink> logger) : IBankObservationAuditSink
{
    private static readonly TimeSpan DeliveryDeadline = TimeSpan.FromSeconds(5);
    private static readonly TimeSpan FailureReportingDeadline = TimeSpan.FromSeconds(5);

    public async Task WriteAsync(BankObservationAuditEvent auditEvent, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(auditEvent);
        ArgumentNullException.ThrowIfNull(auditEvent.Context);
        if (cancellationToken.IsCancellationRequested)
            throw new OperationCanceledException("Bank observation audit cancelled.", cancellationToken);

        using var bounded = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        bounded.CancelAfter(DeliveryDeadline);
        var token = bounded.Token;
        var failure = auditEvent.Lifecycle is BankObservationLifecycle.Rejected or BankObservationLifecycle.Cancelled ||
            auditEvent.Failure.HasValue || auditEvent.LoggingFailed;
        var payload = new
        {
            eventType = auditEvent.EventType,
            correlationId = auditEvent.Context.CorrelationId,
            causationId = auditEvent.Context.CausationId,
            timestampUtc = auditEvent.TimestampUtc,
            source = auditEvent.Source,
            severity = failure ? "HIGH" : auditEvent.Severity,
            operation = auditEvent.Context.Operation?.ToString(),
            failure = auditEvent.Failure?.ToString(),
            loggingFailed = auditEvent.LoggingFailed,
        };
        if (!TryLog(failure ? LogLevel.Error : LogLevel.Information, payload))
            payload = payload with { loggingFailed = true };
        if (payload.loggingFailed)
        {
            failure = true;
            payload = payload with { severity = "HIGH", failure = nameof(BankObservationFailure.AuditUnavailable) };
        }

        string? channel = null;
        string? deliveryFailure = null;
        try
        {
            channel = configuration["BankObservations:TeamsChannelId"];
            if (string.IsNullOrWhiteSpace(channel))
                deliveryFailure = "TEAMS_CHANNEL_UNCONFIGURED";
        }
        catch (Exception)
        {
            deliveryFailure = "TEAMS_CONFIGURATION_FAILED";
        }

        TeamsAlert CreateAlert(string reason) => new(
            channel!, "BANK_OBSERVATION", "HIGH", "Bank observation audit requires attention",
            reason, payload.source, payload.timestampUtc.UtcDateTime,
            new Dictionary<string, string>
            {
                ["eventType"] = payload.eventType,
                ["correlationId"] = payload.correlationId ?? "unavailable",
                ["causationId"] = payload.causationId ?? "unavailable",
            });

        var teamsAttempted = false;
        if (deliveryFailure is null)
        {
            var published = await TryPublishAsync(
                failure ? "korenet-infrastructure-errors" : "sentinel-events", payload, token).ConfigureAwait(false);
            if (!published) deliveryFailure = "AUDIT_PUBLICATION_FAILED";
            if (failure && published && !token.IsCancellationRequested)
            {
                teamsAttempted = true;
                var alerted = await TryAlertAsync(CreateAlert(
                    payload.failure ?? "BANK_OBSERVATION_REQUIRES_ATTENTION"), token).ConfigureAwait(false);
                if (!alerted) deliveryFailure = "TEAMS_NOTIFICATION_FAILED";
            }
        }

        if (payload.loggingFailed) deliveryFailure ??= "LOGGING_FAILED";
        var initialDeliveryCancelled = token.IsCancellationRequested;
        if (initialDeliveryCancelled)
            deliveryFailure = cancellationToken.IsCancellationRequested ? "AUDIT_CANCELLED" : "AUDIT_DEADLINE_EXCEEDED";
        if (deliveryFailure is null) return;

        using var reporting = new CancellationTokenSource(FailureReportingDeadline);
        var delivery = payload with
        {
            eventType = "bank.observation.publication.failed",
            timestampUtc = DateTimeOffset.UtcNow,
            severity = "HIGH",
            failure = deliveryFailure,
        };
        if (!TryLog(LogLevel.Error, delivery))
            delivery = delivery with { loggingFailed = true };
        var reportTask = TryPublishAsync("korenet-infrastructure-errors", delivery, reporting.Token);
        var alertTask = !teamsAttempted && !string.IsNullOrWhiteSpace(channel)
            ? TryAlertAsync(CreateAlert(deliveryFailure), reporting.Token)
            : Task.FromResult(true);
        var reported = await reportTask.ConfigureAwait(false);
        var failureAlerted = await alertTask.ConfigureAwait(false);
        if (cancellationToken.IsCancellationRequested)
            throw new OperationCanceledException("Bank observation audit cancelled.", cancellationToken);
        if (initialDeliveryCancelled)
            throw new InvalidOperationException("Bank observation audit deadline exceeded.");
        throw new InvalidOperationException(reported && failureAlerted
            ? "Bank observation audit or alert delivery failed."
            : "Bank observation audit delivery and failure reporting failed.");
    }

    private async Task<bool> TryPublishAsync(string topic, object payload, CancellationToken token)
    {
        try
        {
            await publisher.PublishAsync(topic, payload, token).WaitAsync(token).ConfigureAwait(false);
            token.ThrowIfCancellationRequested();
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private async Task<bool> TryAlertAsync(TeamsAlert alert, CancellationToken token)
    {
        try
        {
            token.ThrowIfCancellationRequested();
            var delivered = await teams.SendAlertAsync(alert).WaitAsync(token).ConfigureAwait(false);
            token.ThrowIfCancellationRequested();
            return delivered;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private bool TryLog(LogLevel level, object payload)
    {
        try
        {
            logger.Log(level, "{BankObservationAudit}", JsonSerializer.Serialize(payload));
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
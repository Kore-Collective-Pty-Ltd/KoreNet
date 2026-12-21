using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// §51 outbox drain worker. Auto-registered as a singleton IHostedService by
/// the Program.cs assembly scan; each drain iteration opens a scope for the
/// EF context. Polls pending lifecycle events FIFO, publishes each through
/// the configured <see cref="IEventTransport"/>, and journals every attempt
/// to audit.event_deliveries.
///
/// Fail-closed semantics: with no EventTransport:Provider the worker idles —
/// events stay 'pending' (the pending-count gauge is the honest signal), it
/// never pretends delivery. A transport send failure resets the row to
/// 'pending' until the attempt ceiling, then 'failed'.
/// </summary>
public class OutboxPublisherService : BackgroundService
{
    private readonly IServiceProvider _services;
    private readonly IConfiguration _config;
    private readonly ILogger<OutboxPublisherService> _logger;

    private TimeSpan PollInterval => TimeSpan.FromSeconds(
        Math.Clamp(_config.GetValue("EventTransport:PollIntervalSeconds", 5), 1, 300));
    private int BatchSize => Math.Clamp(_config.GetValue("EventTransport:BatchSize", 50), 1, 500);
    private int MaxAttempts => Math.Clamp(_config.GetValue("EventTransport:MaxAttempts", 10), 1, 100);

    public OutboxPublisherService(
        IServiceProvider services, IConfiguration config,
        ILogger<OutboxPublisherService> logger)
    {
        _services = services;
        _config = config;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await DrainOnceAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Outbox drain iteration failed — retrying next interval");
            }
            await Task.Delay(PollInterval, stoppingToken);
        }
    }

    /// <summary>Single drain iteration — also the unit-test seam.</summary>
    public async Task DrainOnceAsync(CancellationToken ct)
    {
        using var scope = _services.CreateScope();
        var factory = scope.ServiceProvider.GetRequiredService<EventTransportFactory>();

        // No provider configured → idle. Events stay pending; this is the
        // fail-closed posture, not an error.
        if (factory.Provider is null)
            return;

        var events = scope.ServiceProvider.GetRequiredService<LifecycleEventService>();
        var db = scope.ServiceProvider.GetRequiredService<OnboardingDbContext>();

        var batch = await events.ClaimBatchAsync(BatchSize, "outbox-publisher", ct);
        if (batch.Count == 0)
            return;

        using var transport = factory.Create();
        foreach (var evt in batch)
        {
            var delivery = new EventDeliveryEntity
            {
                EventId = evt.Id,
                AttemptNo = evt.Attempts,
                Transport = transport.Name
            };
            try
            {
                var result = await transport.PublishAsync(evt, ct);
                delivery.Destination = result.Destination;
                delivery.MessageId = result.MessageId;
                delivery.Outcome = transport.Name == "journal" ? "JOURNALED" : "SENT";
            }
            catch (Exception ex)
            {
                delivery.Destination = string.Empty;
                delivery.Outcome = "FAILED";
                delivery.Error = ex.Message.Length > 1000 ? ex.Message[..1000] : ex.Message;
                var status = await events.MarkPublishFailedAsync(evt.Id, ex.Message, MaxAttempts, ct);
                _logger.LogWarning(ex,
                    "Outbox event {EventId} ({EventType}) transport failed — status {Status}",
                    evt.Id, evt.EventType, status);
            }
            db.Set<EventDeliveryEntity>().Add(delivery);
        }
        await db.SaveChangesAsync(ct);
    }
}

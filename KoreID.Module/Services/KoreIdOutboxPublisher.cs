using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreID.Module.Services;

public sealed class KoreIdOutboxPublisher(
    PostgresKoreIdEntanglementStore store, IMessageBus messageBus,
    IConfiguration configuration, ILogger<KoreIdOutboxPublisher> logger,
    IKoreIdEventTransport transport) : BackgroundService
{
    private readonly string _topic = !string.IsNullOrWhiteSpace(configuration["KoreId:EventsTopic"])
        ? configuration["KoreId:EventsTopic"]!
        : throw new InvalidOperationException("KoreID event delivery requires a configured topic.");

    public async Task<bool> PublishNextAsync(CancellationToken ct)
    {
        var delivery = await store.ClaimEventAsync(ct);
        if (delivery is null) return false;
        try
        {
            await transport.SendAsync(delivery.Envelope, ct).WaitAsync(TimeSpan.FromSeconds(30), ct);
            if (!await store.CompleteEventAsync(delivery, ct))
                throw new InvalidOperationException("KoreID outbox delivery lease expired before completion.");
            return true;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "KoreID event delivery failed {CorrelationId} {KoreId} {Attempts}",
                delivery.Envelope.CorrelationId, delivery.EventId, delivery.Attempts);
            await store.RetryEventAsync(delivery, exception.GetType().Name, ct);
            try
            {
                await messageBus.PublishAsync("korenet-infrastructure-errors",
                    KoreIdEventEnvelope<object>.Create(delivery.Envelope.SenderKoreId,
                        "koreid.outbox.delivery.failed", delivery.Envelope.CorrelationId,
                        new { eventKoreId = delivery.EventId, errorCode = exception.GetType().Name },
                        delivery.EventId, "HIGH")).WaitAsync(TimeSpan.FromSeconds(15), ct);
            }
            catch (Exception routingException)
            {
                logger.LogError(routingException, "KoreID delivery error routing failed {CorrelationId}", delivery.Envelope.CorrelationId);
            }
            return false;
        }
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                if (await PublishNextAsync(stoppingToken)) continue;
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception exception)
            {
                logger.LogError(exception, "KoreID outbox polling failed; pending evidence retained");
            }
            await Task.Delay(TimeSpan.FromSeconds(5), stoppingToken);
        }
    }
}
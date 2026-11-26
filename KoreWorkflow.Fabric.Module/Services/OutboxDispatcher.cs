using Azure.Identity;
using Azure.Messaging.ServiceBus;
using KoreWorkflow.Fabric.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Services;

/// <summary>
/// Publishes outbox rows to Azure Service Bus (workflow events topic; failures/dead-letters to the
/// korenet-errors topic consumed by the Teams error router). Without Service Bus configuration rows stay
/// undispatched and readiness reports the event bus as an activation dependency.
/// </summary>
public sealed class OutboxDispatcher(IServiceScopeFactory scopes, FabricEventOptions options, ILogger<OutboxDispatcher> log, TimeProvider clock)
    : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!options.Configured)
        {
            log.LogWarning("Service Bus not configured; workflow events remain in the kwf.Outbox table until it is.");
            return;
        }

        await using var client = string.IsNullOrWhiteSpace(options.ServiceBusConnectionString)
            ? new ServiceBusClient(options.ServiceBusNamespace, new DefaultAzureCredential())
            : new ServiceBusClient(options.ServiceBusConnectionString);
        var senders = new Dictionary<string, ServiceBusSender>(StringComparer.Ordinal);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await DispatchBatchAsync(client, senders, stoppingToken);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                log.LogError(ex, "Outbox dispatch cycle failed");
            }
            await Task.Delay(TimeSpan.FromSeconds(2), clock, stoppingToken);
        }
    }

    private async Task DispatchBatchAsync(ServiceBusClient client, Dictionary<string, ServiceBusSender> senders, CancellationToken ct)
    {
        using var scope = scopes.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var batch = await db.Outbox.Where(o => o.DispatchedAt == null && o.DispatchAttempts < 20)
            .OrderBy(o => o.Id).Take(50).ToListAsync(ct);
        foreach (var msg in batch)
        {
            if (!senders.TryGetValue(msg.Topic, out var sender))
            {
                sender = senders[msg.Topic] = client.CreateSender(msg.Topic);
            }
            msg.DispatchAttempts++;
            try
            {
                await sender.SendMessageAsync(new ServiceBusMessage(msg.PayloadJson)
                {
                    MessageId = msg.MessageId.ToString("D"),
                    CorrelationId = msg.CorrelationId,
                    Subject = msg.EventType,
                    ContentType = "application/json",
                }, ct);
                msg.DispatchedAt = clock.GetUtcNow();
                msg.LastError = null;
            }
            catch (ServiceBusException ex)
            {
                msg.LastError = ex.Reason.ToString();
                log.LogWarning(ex, "Outbox message {MessageId} dispatch failed", msg.MessageId);
            }
        }
        await db.SaveChangesAsync(ct);
    }
}

using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// EventBus ingress for the cascade engine: receives CascadeEvent payloads
/// from a Service Bus topic subscription and submits them to the engine.
/// Idempotency is the engine's — duplicate deliveries re-return the stored
/// run, never double-execute. Messages that fail validation or fail the run
/// are dead-lettered on the bus for operator recovery.
/// </summary>
public sealed class ServiceBusCascadeListener : BackgroundService
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private readonly ServiceBusProcessor _processor;
    private readonly CascadeEngine _engine;
    private readonly CascadeDefinitionRegistry _registry;
    private readonly ILogger<ServiceBusCascadeListener> _logger;

    public ServiceBusCascadeListener(
        ServiceBusClient client,
        string topic,
        string subscription,
        CascadeEngine engine,
        CascadeDefinitionRegistry registry,
        ILogger<ServiceBusCascadeListener> logger)
    {
        _engine = engine;
        _registry = registry;
        _logger = logger;
        _processor = client.CreateProcessor(topic, subscription,
            new ServiceBusProcessorOptions { MaxConcurrentCalls = 4, AutoCompleteMessages = false });
        _processor.ProcessMessageAsync += OnMessageAsync;
        _processor.ProcessErrorAsync += args =>
        {
            _logger.LogError(args.Exception, "cascade listener error on {Entity}", args.EntityPath);
            return Task.CompletedTask;
        };
    }

    private async Task OnMessageAsync(ProcessMessageEventArgs args)
    {
        CascadeEvent? evt;
        try
        {
            evt = JsonSerializer.Deserialize<CascadeEvent>(args.Message.Body, Json);
        }
        catch (JsonException)
        {
            evt = null;
        }

        if (evt is null || string.IsNullOrEmpty(evt.EventId))
        {
            await args.DeadLetterMessageAsync(args.Message,
                new Dictionary<string, object> { ["reason"] = "unparseable cascade event" });
            return;
        }

        try
        {
            var run = await _engine.ExecuteAsync(_registry.For(evt.Family), evt, ct: args.CancellationToken);
            if (run.Status is RunStatus.Failed or RunStatus.Compensated)
            {
                await args.DeadLetterMessageAsync(args.Message,
                    new Dictionary<string, object> { ["reason"] = $"cascade run {run.Status}" });
                return;
            }
            await args.CompleteMessageAsync(args.Message, args.CancellationToken);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogError(ex, "cascade event {EventId} faulted", evt.EventId);
            await args.AbandonMessageAsync(args.Message, cancellationToken: args.CancellationToken);
        }
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await _processor.StartProcessingAsync(stoppingToken);
        await Task.Delay(Timeout.Infinite, stoppingToken)
            .ContinueWith(_ => { }, TaskContinuationOptions.None);
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        await _processor.StopProcessingAsync(cancellationToken);
        await base.StopAsync(cancellationToken);
    }
}

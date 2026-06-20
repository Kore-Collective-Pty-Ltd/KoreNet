using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that subscribes to Azure Service Bus for Sentinel events.
/// </summary>
public class ServiceBusSubscriptionWorker : BackgroundService
{
    private readonly IEventProcessor _eventProcessor;
    private readonly ServiceBusOptions _options;
    private readonly ILogger<ServiceBusSubscriptionWorker> _logger;
    private ServiceBusClient? _client;
    private ServiceBusProcessor? _processor;

    public ServiceBusSubscriptionWorker(
        IEventProcessor eventProcessor,
        IOptions<ServiceBusOptions> options,
        ILogger<ServiceBusSubscriptionWorker> logger)
    {
        _eventProcessor = eventProcessor;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("ServiceBusSubscriptionWorker starting...");

        if (string.IsNullOrEmpty(_options.ConnectionString))
        {
            _logger.LogWarning("Service Bus connection string not configured. Worker will not process messages.");
            return;
        }

        try
        {
            _client = new ServiceBusClient(_options.ConnectionString);
            
            var processorOptions = new ServiceBusProcessorOptions
            {
                MaxConcurrentCalls = _options.MaxConcurrentCalls,
                PrefetchCount = _options.PrefetchCount,
                AutoCompleteMessages = false
            };

            _processor = _client.CreateProcessor(
                _options.TopicName,
                _options.SubscriptionName,
                processorOptions);

            _processor.ProcessMessageAsync += ProcessMessageAsync;
            _processor.ProcessErrorAsync += ProcessErrorAsync;

            await _processor.StartProcessingAsync(stoppingToken);

            _logger.LogInformation("ServiceBusSubscriptionWorker started. Listening on topic {Topic}, subscription {Subscription}",
                _options.TopicName, _options.SubscriptionName);

            // Keep the worker running
            while (!stoppingToken.IsCancellationRequested)
            {
                await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken);
            }
        }
        catch (OperationCanceledException)
        {
            _logger.LogInformation("ServiceBusSubscriptionWorker stopping...");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in ServiceBusSubscriptionWorker");
            throw;
        }
    }

    private async Task ProcessMessageAsync(ProcessMessageEventArgs args)
    {
        var messageId = args.Message.MessageId;
        _logger.LogDebug("Processing message {MessageId}", messageId);

        try
        {
            var body = args.Message.Body.ToString();
            var eventEnvelope = JsonSerializer.Deserialize<EventEnvelope>(body, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            if (eventEnvelope == null)
            {
                _logger.LogWarning("Failed to deserialize message {MessageId}", messageId);
                await args.DeadLetterMessageAsync(args.Message, "DeserializationFailed", "Could not deserialize event envelope");
                return;
            }

            var result = await _eventProcessor.ProcessEventAsync(eventEnvelope);

            if (result.Success)
            {
                await args.CompleteMessageAsync(args.Message);
                _logger.LogDebug("Message {MessageId} completed successfully", messageId);
            }
            else if (result.IsDuplicate)
            {
                await args.CompleteMessageAsync(args.Message);
                _logger.LogDebug("Message {MessageId} was duplicate, completed", messageId);
            }
            else
            {
                // Abandon for retry
                await args.AbandonMessageAsync(args.Message);
                _logger.LogWarning("Message {MessageId} abandoned for retry: {Error}", messageId, result.ErrorMessage);
            }
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "JSON deserialization error for message {MessageId}", messageId);
            await args.DeadLetterMessageAsync(args.Message, "JsonError", ex.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing message {MessageId}", messageId);
            await args.AbandonMessageAsync(args.Message);
        }
    }

    private Task ProcessErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception, "Service Bus error. Source: {Source}, Namespace: {Namespace}, EntityPath: {EntityPath}",
            args.ErrorSource, args.FullyQualifiedNamespace, args.EntityPath);
        return Task.CompletedTask;
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        _logger.LogInformation("ServiceBusSubscriptionWorker stopping...");

        if (_processor != null)
        {
            await _processor.StopProcessingAsync(cancellationToken);
            await _processor.DisposeAsync();
        }

        if (_client != null)
        {
            await _client.DisposeAsync();
        }

        await base.StopAsync(cancellationToken);
    }
}

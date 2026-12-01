using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.Payments.SA.Infrastructure.Persistence;
using KoreNet.Persistence.SqlServer.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Integration.ServiceBus;

public sealed class PaymentsServiceBusConsumer : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<PaymentsServiceBusConsumer> _logger;
    private readonly ServiceBusClient? _client;
    private readonly List<ServiceBusProcessor> _processors = new();
    private readonly ConsumerOptions _options;

    public PaymentsServiceBusConsumer(
        IServiceScopeFactory scopeFactory,
        IConfiguration configuration,
        ILogger<PaymentsServiceBusConsumer> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _options = new ConsumerOptions();
        configuration.GetSection("Messaging:Consumer").Bind(_options);

        var connectionString = configuration.GetConnectionString("ServiceBus")
            ?? configuration["Messaging:ServiceBus:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

        if (!string.IsNullOrEmpty(connectionString))
        {
            _client = new ServiceBusClient(connectionString, new ServiceBusClientOptions
            {
                TransportType = ServiceBusTransportType.AmqpTcp,
                RetryOptions = new ServiceBusRetryOptions
                {
                    Mode = ServiceBusRetryMode.Exponential,
                    MaxRetries = 5,
                    Delay = TimeSpan.FromSeconds(1),
                    MaxDelay = TimeSpan.FromSeconds(30)
                }
            });
        }
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (_client is null)
        {
            _logger.LogWarning("PaymentsServiceBusConsumer: No Service Bus connection. Consumer disabled.");
            return;
        }

        var subscriptions = new[]
        {
            ("payments-sa-transactions", "payments-sa-worker"),
            ("payments-sa-settlement", "payments-sa-worker"),
            ("payments-sa-compliance", "payments-sa-worker"),
            ("payments-sa-visibility", "payments-sa-worker")
        };

        foreach (var (topic, subscription) in subscriptions)
        {
            var processor = _client.CreateProcessor(topic, subscription, new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls = _options.MaxConcurrentCalls,
                PrefetchCount = _options.PrefetchCount,
                ReceiveMode = ServiceBusReceiveMode.PeekLock,
                MaxAutoLockRenewalDuration = TimeSpan.FromMinutes(5)
            });

            processor.ProcessMessageAsync += async args =>
            {
                await ProcessMessageAsync(args, topic, stoppingToken);
            };

            processor.ProcessErrorAsync += args =>
            {
                _logger.LogError(args.Exception,
                    "Consumer error on {Topic}/{Subscription}: {Source}",
                    topic, subscription, args.ErrorSource);
                return Task.CompletedTask;
            };

            await processor.StartProcessingAsync(stoppingToken);
            _processors.Add(processor);

            _logger.LogInformation("Subscribed to {Topic}/{Subscription}", topic, subscription);
        }

        await Task.Delay(Timeout.Infinite, stoppingToken);
    }

    private async Task ProcessMessageAsync(
        ProcessMessageEventArgs args,
        string topic,
        CancellationToken ct)
    {
        var messageId = args.Message.MessageId;
        var consumerName = $"payments-sa-{topic}";

        using var scope = _scopeFactory.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<PaymentsSADbContext>();

        var alreadyProcessed = await dbContext.IdempotencyKeys
            .AnyAsync(k => k.MessageId == messageId && k.ConsumerName == consumerName, ct);

        if (alreadyProcessed)
        {
            _logger.LogDebug("Message {MessageId} already processed by {Consumer}. Skipping.", messageId, consumerName);
            await args.CompleteMessageAsync(args.Message, ct);
            return;
        }

        try
        {
            var eventType = args.Message.ApplicationProperties.TryGetValue("EventType", out var et)
                ? et?.ToString() : args.Message.Subject;

            _logger.LogInformation(
                "Processing message {MessageId} from {Topic} EventType={EventType}",
                messageId, topic, eventType);

            await HandleMessageByTypeAsync(eventType, args.Message.Body.ToString(), scope.ServiceProvider, ct);

            var idempotencyRecord = new IdempotencyRecord
            {
                MessageId = messageId,
                BusinessKey = args.Message.CorrelationId,
                ConsumerName = consumerName,
                ExpiresAt = DateTime.UtcNow.AddDays(30)
            };

            await dbContext.IdempotencyKeys.AddAsync(idempotencyRecord, ct);
            await dbContext.SaveChangesAsync(ct);

            await args.CompleteMessageAsync(args.Message, ct);

            _logger.LogDebug("Message {MessageId} processed successfully", messageId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process message {MessageId} from {Topic}", messageId, topic);

            // KoreNet doctrine: every caught error is logged AND routed to the mapped
            // Service Bus error topic with correlationId + severity — never silent.
            var correlationId = string.IsNullOrEmpty(args.Message.CorrelationId) ? messageId : args.Message.CorrelationId;
            await PublishErrorEventAsync(topic, correlationId, "PAYMENTS_SA_PROCESSING_FAILED", ex.Message, "HIGH", ct);

            if (args.Message.DeliveryCount >= _options.MaxDeliveryAttempts)
            {
                _logger.LogError(
                    "Message {MessageId} exceeded max delivery attempts ({Count}). Dead-lettering.",
                    messageId, args.Message.DeliveryCount);
                await args.DeadLetterMessageAsync(args.Message,
                    deadLetterReason: "MaxDeliveryAttemptsExceeded",
                    deadLetterErrorDescription: ex.Message,
                    cancellationToken: ct);
            }
            else
            {
                await args.AbandonMessageAsync(args.Message, cancellationToken: ct);
            }
        }
    }

    private Task HandleMessageByTypeAsync(
        string? eventType,
        string payload,
        IServiceProvider serviceProvider,
        CancellationToken ct)
    {
        switch (eventType)
        {
            case "TransactionCreated":
                _logger.LogInformation("Handling TransactionCreated event");
                break;

            case "VisibilityStateChanged":
                _logger.LogInformation("Handling VisibilityStateChanged event");
                break;

            case "TransactionSettled":
                _logger.LogInformation("Handling TransactionSettled event");
                break;

            case "ComplianceEventRecorded":
                _logger.LogInformation("Handling ComplianceEventRecorded event");
                break;

            case "TransactionEscalated":
                _logger.LogInformation("Handling TransactionEscalated event");
                break;

            default:
                _logger.LogWarning("Unknown event type: {EventType}", eventType);
                break;
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Routes a processing failure to the mapped KoreNet error topic
    /// (<c>korenet-settlement-errors</c> for the settlement corridor,
    /// <c>korenet-payment-errors</c> otherwise) as a structured JSON event with
    /// correlationId + severity, per the KoreNet error-routing doctrine. Publishing
    /// failures are themselves logged and swallowed so the error path can never crash
    /// the consumer loop.
    /// </summary>
    private async Task PublishErrorEventAsync(
        string sourceTopic, string correlationId, string errorCode, string message, string severity, CancellationToken ct)
    {
        if (_client is null)
        {
            return;
        }

        var isSettlement = sourceTopic == "payments-sa-settlement";
        var errorTopic = isSettlement ? "korenet-settlement-errors" : "korenet-payment-errors";
        var category = isSettlement ? "settlement" : "payment";

        try
        {
            await using var sender = _client.CreateSender(errorTopic);
            var payload = JsonSerializer.Serialize(new
            {
                correlationId,
                severity,
                topic = errorTopic,
                source = "payments-sa-consumer",
                timestamp = DateTime.UtcNow.ToString("O"),
                error = new { code = errorCode, message, category },
                context = new { sourceTopic }
            });

            var errorMessage = new ServiceBusMessage(payload)
            {
                ContentType = "application/json",
                CorrelationId = correlationId,
                Subject = errorCode
            };
            errorMessage.ApplicationProperties["severity"] = severity;

            await sender.SendMessageAsync(errorMessage, ct);
        }
        catch (Exception publishEx)
        {
            _logger.LogError(publishEx,
                "Failed to publish error event to {ErrorTopic}. CorrelationId={CorrelationId}",
                errorTopic, correlationId);
        }
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        foreach (var processor in _processors)
        {
            await processor.StopProcessingAsync(cancellationToken);
            await processor.DisposeAsync();
        }
        _processors.Clear();

        if (_client is not null)
        {
            await _client.DisposeAsync();
        }

        await base.StopAsync(cancellationToken);
    }
}

public sealed class ConsumerOptions
{
    public int MaxConcurrentCalls { get; set; } = 10;
    public int PrefetchCount { get; set; } = 20;
    public int MaxDeliveryAttempts { get; set; } = 5;
}

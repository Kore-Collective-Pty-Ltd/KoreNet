using System;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Concurrent;
using Azure.Messaging.ServiceBus;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Background service that listens for transaction events on Azure Service Bus
    /// Replaces the RabbitMQ-based TransactionEventListenerService
    /// </summary>
    public class ServiceBusTransactionEventListenerService : BackgroundService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly IConfiguration _configuration;
        private readonly ILogger<ServiceBusTransactionEventListenerService> _logger;
        private ServiceBusClient? _client;
        private readonly ConcurrentDictionary<string, ServiceBusProcessor> _processors = new();

        // Queue names that map to the RabbitMQ exchanges/queues
        private static readonly string[] QueueNames = new[]
        {
            "korenet.vault.events",
            "korenet.bank.events",
            "korenet.compliance.events",
            "korenet.settlement.events"
        };

        public ServiceBusTransactionEventListenerService(
            IServiceProvider serviceProvider,
            IConfiguration configuration,
            ILogger<ServiceBusTransactionEventListenerService> logger)
        {
            _serviceProvider = serviceProvider;
            _configuration = configuration;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            // (Slice G) Workload-Identity-first.  The factory prefers FQDN +
            // DefaultAzureCredential, falls back to a managed connection string,
            // and returns null when neither is configured (fail-closed).
            _client = ServiceBusClientFactory.Create(
                _configuration,
                _logger,
                configurationSection: "Events:ServiceBus",
                clientLabel: "transaction-event-listener");

            if (_client is null)
            {
                _logger.LogWarning(
                    "ServiceBusTransactionEventListenerService: No Workload-Identity FQDN and no managed " +
                    "connection string configured; transaction event listener disabled.");
                return;
            }

            try
            {
                await InitializeServiceBusAsync(stoppingToken);
                await StartListeningAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to start Service Bus transaction event listener");
            }
        }

        private async Task InitializeServiceBusAsync(CancellationToken stoppingToken)
        {
            if (_client is null)
                return;

            foreach (var queueName in QueueNames)
            {
                if (stoppingToken.IsCancellationRequested) break;

                try
                {
                    var processor = _client.CreateProcessor(queueName, new ServiceBusProcessorOptions
                    {
                        AutoCompleteMessages = false,
                        MaxConcurrentCalls = 1,
                        PrefetchCount = 10,
                        ReceiveMode = ServiceBusReceiveMode.PeekLock
                    });

                    processor.ProcessMessageAsync += async args =>
                    {
                        await ProcessMessageAsync(queueName, args);
                    };

                    processor.ProcessErrorAsync += args =>
                    {
                        _logger.LogError(args.Exception, "Error processing message from queue {Queue}: {Error}",
                            queueName, args.Exception.Message);
                        return Task.CompletedTask;
                    };

                    _processors[queueName] = processor;
                    _logger.LogInformation("Service Bus processor created for queue: {Queue}", queueName);
                }
                catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
                {
                    _logger.LogWarning("Queue '{Queue}' not found in Azure Service Bus. Skipping.", queueName);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to create processor for queue: {Queue}", queueName);
                }
            }

            _logger.LogInformation("Azure Service Bus initialized for transaction event listening");
        }

        private async Task ProcessMessageAsync(string queueName, ProcessMessageEventArgs args)
        {
            try
            {
                using var scope = _serviceProvider.CreateScope();
                var handler = scope.ServiceProvider.GetRequiredService<TransactionEventHandler>();

                var body = args.Message.Body.ToString();
                var routingKey = args.Message.Subject ?? DeriveRoutingKey(queueName, args.Message);

                _logger.LogDebug("Received message from {Queue}: {RoutingKey}", queueName, routingKey);

                await handler.HandleAsync(routingKey, body);

                // Acknowledge the message
                await args.CompleteMessageAsync(args.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process message from {Queue}: {RoutingKey}",
                    queueName, args.Message.Subject);

                // Abandon the message to allow retry
                await args.AbandonMessageAsync(args.Message);
            }
        }

        private string DeriveRoutingKey(string queueName, ServiceBusReceivedMessage message)
        {
            // Derive routing key from queue name if Subject is not set
            // e.g., "korenet.vault.events" -> "vault.transfer.unknown"
            if (queueName.Contains("vault")) return "vault.transfer.unknown";
            if (queueName.Contains("bank")) return "bank.transfer.unknown";
            if (queueName.Contains("compliance")) return "compliance.check.unknown";
            if (queueName.Contains("settlement")) return "settlement.unknown";
            return "unknown";
        }

        private async Task StartListeningAsync(CancellationToken stoppingToken)
        {
            // Start all processors
            foreach (var (queueName, processor) in _processors)
            {
                try
                {
                    await processor.StartProcessingAsync(stoppingToken);
                    _logger.LogInformation("Started listening on queue: {Queue}", queueName);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to start processor for queue: {Queue}", queueName);
                }
            }

            _logger.LogInformation("Started listening for transaction events on Azure Service Bus");

            // Keep the service running until cancellation is requested
            try
            {
                await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken);
            }
            catch (OperationCanceledException)
            {
                _logger.LogInformation("Transaction event listener stopping");
            }
        }

        public override async Task StopAsync(CancellationToken cancellationToken)
        {
            _logger.LogInformation("Stopping Service Bus transaction event listener");

            foreach (var (queueName, processor) in _processors)
            {
                try
                {
                    await processor.StopProcessingAsync(cancellationToken);
                    await processor.DisposeAsync();
                    _logger.LogInformation("Stopped processor for queue: {Queue}", queueName);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error stopping processor for queue: {Queue}", queueName);
                }
            }
            _processors.Clear();

            if (_client != null)
            {
                await _client.DisposeAsync();
            }

            await base.StopAsync(cancellationToken);
        }
    }
}

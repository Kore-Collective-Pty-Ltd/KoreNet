using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Ingestion.Adapters.ServiceBus
{
    public class AzureServiceBusAdapter : IServiceBusSourceAdapter, IAsyncDisposable
    {
        private readonly ILogger<AzureServiceBusAdapter> _logger;
        private readonly ServiceBusConfig _config;
        private ServiceBusClient? _client;
        private readonly Dictionary<string, ServiceBusProcessor> _processors = new();
        private readonly List<TransactionUnified> _receivedTransactions = new();
        private readonly object _lock = new();
        private bool _disposed;

        public string SourceName => "AzureServiceBus";
        public string SourceType => "ServiceBus";
        public bool IsEnabled => _config.Enabled;

        public AzureServiceBusAdapter(
            ILogger<AzureServiceBusAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.KoreNetSources.ServiceBus;
        }

        private ServiceBusClient GetClient()
        {
            if (_client == null && !string.IsNullOrEmpty(_config.ConnectionString))
            {
                _client = new ServiceBusClient(_config.ConnectionString);
            }
            return _client ?? throw new InvalidOperationException("ServiceBus client not initialized"); // Production: operation guard
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("Azure Service Bus adapter is disabled or connection string is empty");
                return false;
            }

            try
            {
                var client = GetClient();
                var sender = client.CreateSender(_config.Topics.FirstOrDefault() ?? "transactions.core");
                await sender.CloseAsync(ct);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Azure Service Bus");
                return false;
            }
        }

        public async Task<SourceIngestionResult> IngestTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new SourceIngestionResult
            {
                SourceName = SourceName
            };

            if (!IsEnabled)
            {
                result.Success = false;
                result.ErrorMessage = "Azure Service Bus adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting messages from Azure Service Bus. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var messages = await GetPendingMessagesAsync(ct);

                foreach (var msg in messages)
                {
                    var transaction = ParseMessageToTransaction(msg);
                    if (transaction != null)
                    {
                        if (transaction.CreatedAt >= dateFrom && transaction.CreatedAt <= dateTo)
                        {
                            if (accountFilter == null || accountFilter.Count == 0 ||
                                accountFilter.Contains(transaction.KoreId ?? "") ||
                                accountFilter.Contains(transaction.VaultId ?? "") ||
                                accountFilter.Contains(transaction.SenderAccountId ?? "") ||
                                accountFilter.Contains(transaction.ReceiverAccountId ?? ""))
                            {
                                result.Transactions.Add(transaction);
                            }
                        }
                    }
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} messages from Azure Service Bus in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest messages from Azure Service Bus");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task SubscribeToTopicsAsync(
            Func<TransactionUnified, Task> onTransactionReceived,
            CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("Cannot subscribe: Azure Service Bus adapter is disabled");
                return;
            }

            try
            {
                var client = GetClient();

                foreach (var topic in _config.Topics)
                {
                    var subscriptionName = $"omniview-{Environment.MachineName}";

                    var processor = client.CreateProcessor(topic, subscriptionName, new ServiceBusProcessorOptions
                    {
                        AutoCompleteMessages = false,
                        MaxConcurrentCalls = 10,
                        PrefetchCount = 20
                    });

                    processor.ProcessMessageAsync += async args =>
                    {
                        try
                        {
                            var transaction = ParseMessageToTransaction(args.Message);
                            if (transaction != null)
                            {
                                await onTransactionReceived(transaction);
                            }
                            await args.CompleteMessageAsync(args.Message, ct);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Error processing message from {Topic}", topic);
                            await args.AbandonMessageAsync(args.Message, cancellationToken: ct);
                        }
                    };

                    processor.ProcessErrorAsync += args =>
                    {
                        _logger.LogError(args.Exception, "Error in Service Bus processor for {Topic}", topic);
                        return Task.CompletedTask; // Production: sync completion
                    };

                    await processor.StartProcessingAsync(ct);
                    _processors[topic] = processor;

                    _logger.LogInformation("Subscribed to Service Bus topic: {Topic}", topic);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to subscribe to Azure Service Bus topics");
            }
        }

        public async Task<List<ServiceBusReceivedMessage>> GetPendingMessagesAsync(CancellationToken ct = default)
        {
            var messages = new List<ServiceBusReceivedMessage>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return messages;
            }

            try
            {
                var client = GetClient();

                foreach (var topic in _config.Topics)
                {
                    var subscriptionName = $"omniview-{Environment.MachineName}";

                    var receiver = client.CreateReceiver(topic, subscriptionName, new ServiceBusReceiverOptions
                    {
                        ReceiveMode = ServiceBusReceiveMode.PeekLock
                    });

                    var batch = await receiver.ReceiveMessagesAsync(100, TimeSpan.FromSeconds(5), ct);
                    messages.AddRange(batch);

                    await receiver.CloseAsync(ct);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get pending messages from Azure Service Bus");
            }

            return messages;
        }

        private TransactionUnified? ParseMessageToTransaction(ServiceBusReceivedMessage message)
        {
            try
            {
                var body = message.Body.ToString();
                var messageData = JsonSerializer.Deserialize<ServiceBusTransactionMessage>(body);

                if (messageData == null)
                {
                    return null;
                }

                var transaction = new TransactionUnified
                {
                    TransactionId = messageData.transactionId ?? message.MessageId,
                    KoreId = messageData.koreId,
                    VaultId = messageData.vaultId,
                    Uetr = messageData.uetr,
                    Amount = messageData.amount ?? 0,
                    Currency = messageData.currency ?? "USD",
                    Type = MapTransactionType(messageData.type),
                    Direction = MapDirection(messageData.direction),
                    Status = MapStatus(messageData.status),
                    VisibilityState = MapVisibilityState(messageData.visibilityState),
                    CreatedAt = messageData.createdAt ?? message.EnqueuedTime.UtcDateTime,
                    ProcessedAt = messageData.processedAt,
                    SenderAccountId = messageData.senderAccountId,
                    ReceiverAccountId = messageData.receiverAccountId,
                    Reference = messageData.reference,
                    Narrative = messageData.narrative
                };

                transaction.SourceSystems.Add(SourceName);
                transaction.SourceMetadata["topic"] = message.Subject ?? "unknown";
                transaction.SourceMetadata["message_id"] = message.MessageId;
                transaction.SourceMetadata["enqueued_time"] = message.EnqueuedTime.ToString("O");

                return transaction;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to parse Service Bus message to transaction");
                return null;
            }
        }

        private TransactionType MapTransactionType(string? type) => type?.ToUpper() switch
        {
            "TRANSFER" => TransactionType.InternalTransfer,
            "VAULT_TRANSFER" => TransactionType.VaultTransfer,
            "CRYPTO_TRANSFER" => TransactionType.CryptoTransfer,
            "SWIFT" => TransactionType.SwiftTransfer,
            "CARD" => TransactionType.CardTransaction,
            "GATEWAY" => TransactionType.PaymentGateway,
            _ => TransactionType.InternalTransfer
        };

        private TransactionDirection MapDirection(string? direction) => direction?.ToUpper() switch
        {
            "INBOUND" => TransactionDirection.Inbound,
            "OUTBOUND" => TransactionDirection.Outbound,
            "INTERNAL" => TransactionDirection.Internal,
            _ => TransactionDirection.Unknown
        };

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "PENDING" => TransactionStatus.Pending,
            "PROCESSING" => TransactionStatus.Processing,
            "COMPLETED" => TransactionStatus.Completed,
            "SETTLED" => TransactionStatus.Settled,
            "FAILED" => TransactionStatus.Failed,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? state) => state?.ToUpper() switch
        {
            "VISIBLE" => VisibilityState.Visible,
            "DEPENDABLE" => VisibilityState.Dependable,
            "AVAILABLE" => VisibilityState.Available,
            "SPENDABLE" => VisibilityState.Spendable,
            _ => VisibilityState.NotVisible
        };

        public async ValueTask DisposeAsync()
        {
            // Fault-isolated, idempotent disposal. This adapter is registered
            // scoped, so OmniViewVisibilityWorker disposes one instance per
            // ingestion cycle through the DI container; any exception escaping
            // DisposeAsync surfaces as the async-disposal error noise seen in
            // production. A single faulted processor must never prevent the
            // remaining processors or the shared client from being released,
            // and disposal itself must never throw.
            List<ServiceBusProcessor> processors;
            ServiceBusClient? client;
            lock (_lock)
            {
                if (_disposed)
                {
                    return;
                }
                _disposed = true;
                processors = new List<ServiceBusProcessor>(_processors.Values);
                _processors.Clear();
                client = _client;
                _client = null;
            }

            foreach (var processor in processors)
            {
                try
                {
                    await processor.StopProcessingAsync();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error stopping Service Bus processor during adapter disposal");
                }

                try
                {
                    await processor.DisposeAsync();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error disposing Service Bus processor during adapter disposal");
                }
            }

            if (client != null)
            {
                try
                {
                    await client.DisposeAsync();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error disposing Service Bus client during adapter disposal");
                }
            }

            GC.SuppressFinalize(this);
        }

        private class ServiceBusTransactionMessage
        {
            public string? transactionId { get; set; }
            public string? koreId { get; set; }
            public string? vaultId { get; set; }
            public string? uetr { get; set; }
            public decimal? amount { get; set; }
            public string? currency { get; set; }
            public string? type { get; set; }
            public string? direction { get; set; }
            public string? status { get; set; }
            public string? visibilityState { get; set; }
            public DateTime? createdAt { get; set; }
            public DateTime? processedAt { get; set; }
            public string? senderAccountId { get; set; }
            public string? receiverAccountId { get; set; }
            public string? reference { get; set; }
            public string? narrative { get; set; }
        }
    }
}

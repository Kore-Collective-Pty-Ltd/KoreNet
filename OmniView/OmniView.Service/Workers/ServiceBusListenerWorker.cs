using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Service.Workers
{
    public class ServiceBusListenerWorker : BackgroundService
    {
        private readonly ILogger<ServiceBusListenerWorker> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly OmniViewConfiguration _config;
        private ServiceBusClient? _serviceBusClient;
        private readonly List<ServiceBusProcessor> _processors = new();

        private static readonly string[] Topics = new[]
        {
            "transactions.core",
            "transactions.bank",
            "transactions.vault",
            "transactions.chain",
            "transactions.card",
            "transactions.gateway",
            "krpt.triggers",
            "uv.events"
        };

        public ServiceBusListenerWorker(
            ILogger<ServiceBusListenerWorker> logger,
            IServiceScopeFactory scopeFactory,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _scopeFactory = scopeFactory;
            _config = config.Value;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var serviceBusConfig = _config.KoreNetSources.ServiceBus;

            if (!serviceBusConfig.Enabled || string.IsNullOrEmpty(serviceBusConfig.ConnectionString))
            {
                _logger.LogWarning("Service Bus listener is disabled or connection string is empty");
                return;
            }

            try
            {
                _logger.LogInformation("Starting Service Bus listener");

                _serviceBusClient = new ServiceBusClient(serviceBusConfig.ConnectionString);

                foreach (var topic in serviceBusConfig.Topics)
                {
                    var subscriptionName = $"omniview-{Environment.MachineName}";

                    try
                    {
                        var processor = _serviceBusClient.CreateProcessor(
                            topic,
                            subscriptionName,
                            new ServiceBusProcessorOptions
                            {
                                AutoCompleteMessages = false,
                                MaxConcurrentCalls = 10,
                                PrefetchCount = 20
                            });

                        processor.ProcessMessageAsync += async args =>
                        {
                            await ProcessMessageAsync(topic, args, stoppingToken);
                        };

                        processor.ProcessErrorAsync += args =>
                        {
                            _logger.LogError(args.Exception, "Error processing message from {Topic}", topic);
                            return Task.CompletedTask;
                        };

                        await processor.StartProcessingAsync(stoppingToken);
                        _processors.Add(processor);

                        _logger.LogInformation("Started listening to topic: {Topic}", topic);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to start processor for topic {Topic}", topic);
                    }
                }

                await Task.Delay(Timeout.Infinite, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Service Bus listener");
            }
            finally
            {
                await StopProcessorsAsync();
            }
        }

        private async Task ProcessMessageAsync(
            string topic,
            ProcessMessageEventArgs args,
            CancellationToken ct)
        {
            try
            {
                var body = args.Message.Body.ToString();
                _logger.LogDebug("Received message from {Topic}: {Body}", topic, body);

                using var scope = _scopeFactory.CreateScope();
                var mergeEngine = scope.ServiceProvider.GetRequiredService<ILedgerMergeEngine>();
                var visibilityEnforcer = scope.ServiceProvider.GetRequiredService<ILickVisibilityEnforcer>();
                var uvEngine = scope.ServiceProvider.GetRequiredService<IUvEngine>();

                var transaction = ParseTransaction(topic, body);

                if (transaction != null)
                {
                    await ProcessTransactionAsync(transaction, mergeEngine, visibilityEnforcer, uvEngine, ct);
                }

                await args.CompleteMessageAsync(args.Message, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing message from {Topic}", topic);
                await args.AbandonMessageAsync(args.Message, cancellationToken: ct);
            }
        }

        private TransactionUnified? ParseTransaction(string topic, string body)
        {
            try
            {
                var options = new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                };

                var message = JsonSerializer.Deserialize<ServiceBusTransactionMessage>(body, options);

                if (message == null) return null;

                var transaction = new TransactionUnified
                {
                    TransactionId = message.TransactionId ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Uetr = message.Uetr,
                    KoreId = message.KoreId,
                    VaultId = message.VaultId,
                    Amount = message.Amount,
                    Currency = message.Currency ?? "USD",
                    Type = ParseTransactionType(message.Type),
                    Direction = message.Direction?.ToLower() == "outbound"
                        ? TransactionDirection.Outbound
                        : TransactionDirection.Inbound,
                    Status = ParseTransactionStatus(message.Status),
                    VisibilityState = VisibilityState.Visible,
                    CreatedAt = message.Timestamp ?? DateTime.UtcNow,
                    SenderAccountId = message.SenderAccountId,
                    SenderName = message.SenderName,
                    ReceiverAccountId = message.ReceiverAccountId,
                    ReceiverName = message.ReceiverName,
                    Reference = message.Reference,
                    Narrative = message.Narrative
                };

                transaction.SourceSystems.Add($"ServiceBus_{topic}");

                return transaction;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to parse transaction from message");
                return null;
            }
        }

        private async Task ProcessTransactionAsync(
            TransactionUnified transaction,
            ILedgerMergeEngine mergeEngine,
            ILickVisibilityEnforcer visibilityEnforcer,
            IUvEngine uvEngine,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Processing real-time transaction {TransactionId}. Amount: {Amount} {Currency}",
                transaction.TransactionId, transaction.Amount, transaction.Currency);

            if (transaction.Status == TransactionStatus.Completed || transaction.Status == TransactionStatus.Settled)
            {
                var targetState = transaction.Status == TransactionStatus.Settled
                    ? VisibilityState.Spendable
                    : VisibilityState.Available;

                var level = transaction.Amount >= 150_000_000 ? LickLevel.Sovereign : LickLevel.Standard;

                var result = await visibilityEnforcer.EnforceVisibilityAsync(transaction, targetState, level, ct);

                if (result.Success)
                {
                    _logger.LogInformation(
                        "Real-time visibility enforced for {TransactionId}: {State}",
                        transaction.TransactionId, result.NewState);

                    await uvEngine.BroadcastTransactionAsync(transaction, null, ct);
                }
            }
        }

        private TransactionType ParseTransactionType(string? type) => type?.ToLower() switch
        {
            "swift" or "swift_transfer" => TransactionType.SwiftTransfer,
            "bank" or "bank_transfer" => TransactionType.BankTransfer,
            "vault" or "vault_transfer" => TransactionType.VaultTransfer,
            "crypto" or "crypto_transfer" => TransactionType.CryptoTransfer,
            "card" or "card_payment" => TransactionType.CardPayment,
            "gateway" or "gateway_payment" => TransactionType.GatewayPayment,
            "escrow" => TransactionType.EscrowDeposit,
            "flash_loan" => TransactionType.FlashLoan,
            _ => TransactionType.Unknown
        };

        private TransactionStatus ParseTransactionStatus(string? status) => status?.ToLower() switch
        {
            "pending" => TransactionStatus.Pending,
            "processing" => TransactionStatus.Processing,
            "completed" => TransactionStatus.Completed,
            "settled" => TransactionStatus.Settled,
            "failed" => TransactionStatus.Failed,
            "cancelled" => TransactionStatus.Cancelled,
            "rejected" => TransactionStatus.Rejected,
            "reversed" => TransactionStatus.Reversed,
            "on_hold" => TransactionStatus.OnHold,
            _ => TransactionStatus.Unknown
        };

        private async Task StopProcessorsAsync()
        {
            foreach (var processor in _processors)
            {
                try
                {
                    await processor.StopProcessingAsync();
                    await processor.DisposeAsync();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Error stopping processor");
                }
            }

            if (_serviceBusClient != null)
            {
                await _serviceBusClient.DisposeAsync();
            }

            _logger.LogInformation("Service Bus listener stopped");
        }

        private class ServiceBusTransactionMessage
        {
            public string? TransactionId { get; set; }
            public string? Uetr { get; set; }
            public string? KoreId { get; set; }
            public string? VaultId { get; set; }
            public string? Type { get; set; }
            public string? Direction { get; set; }
            public string? Status { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? SenderAccountId { get; set; }
            public string? SenderName { get; set; }
            public string? ReceiverAccountId { get; set; }
            public string? ReceiverName { get; set; }
            public string? Reference { get; set; }
            public string? Narrative { get; set; }
            public DateTime? Timestamp { get; set; }
        }
    }
}

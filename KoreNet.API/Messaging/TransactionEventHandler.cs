using global::Common.Fabric.Messaging;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Text.Json;

namespace KoreNet.API.Messaging
{
    /// <summary>
    /// Message handler for transaction-related events from Azure Service Bus/Redis
    /// </summary>
    public class TransactionEventHandler : IMessageHandler
    {
        private readonly ITransactionProcessorService _processorService;
        private readonly ILogger<TransactionEventHandler> _logger;

        public TransactionEventHandler(
            ITransactionProcessorService processorService,
            ILogger<TransactionEventHandler> logger)
        {
            _processorService = processorService;
            _logger = logger;
        }

        public async Task HandleAsync(string topic, string message)
        {
            try
            {
                _logger.LogInformation("Received message on topic: {Topic}", topic);

                switch (topic.ToLowerInvariant())
                {
                    case "vault.transfer.created":
                        await HandleVaultTransferCreated(message);
                        break;

                    case "bank.transfer.acknowledged":
                        await HandleBankTransferAcknowledged(message);
                        break;

                    case "compliance.check.completed":
                        await HandleComplianceCheckCompleted(message);
                        break;

                    case "settlement.request":
                        await HandleSettlementRequest(message);
                        break;

                    default:
                        _logger.LogWarning("Unhandled topic: {Topic}", topic);
                        break;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to handle message on topic: {Topic}", topic);
                throw;
            }
        }

        private async Task HandleVaultTransferCreated(string message)
        {
            var transferEvent = JsonSerializer.Deserialize<VaultTransferCreatedEvent>(message);
            if (transferEvent == null) return;

            _logger.LogInformation("Processing vault transfer event: {TransferId}", transferEvent.TransferId);

            // Convert vault transfer to transaction processor format
            var webhookRequest = new TransactionEventWebhookRequest
            {
                EventType = "vault_transfer_created",
                TransactionId = transferEvent.TransferId,
                Status = "pending",
                EventData = new Dictionary<string, object>
                {
                    ["amount"] = transferEvent.Amount,
                    ["currency"] = transferEvent.Currency,
                    ["fromVaultId"] = transferEvent.FromVaultId,
                    ["toVaultId"] = transferEvent.ToVaultId,
                    ["timestamp"] = transferEvent.Timestamp
                }
            };

            await _processorService.HandleTransactionEventAsync(webhookRequest);
        }

        private async Task HandleBankTransferAcknowledged(string message)
        {
            var ackEvent = JsonSerializer.Deserialize<BankTransferAckEvent>(message);
            if (ackEvent == null) return;

            _logger.LogInformation("Processing bank ACK event: {TransactionId}", ackEvent.TransactionId);

            var webhookRequest = new TransactionEventWebhookRequest
            {
                EventType = "bank_transfer_acknowledged",
                TransactionId = ackEvent.TransactionId,
                Status = ackEvent.Success ? "acknowledged" : "failed",
                EventData = new Dictionary<string, object>
                {
                    ["bankReference"] = ackEvent.BankReference ?? "",
                    ["success"] = ackEvent.Success,
                    ["errorMessage"] = ackEvent.ErrorMessage ?? "",
                    ["timestamp"] = ackEvent.Timestamp
                }
            };

            await _processorService.HandleTransactionEventAsync(webhookRequest);
        }

        private async Task HandleComplianceCheckCompleted(string message)
        {
            var complianceEvent = JsonSerializer.Deserialize<ComplianceCheckEvent>(message);
            if (complianceEvent == null) return;

            _logger.LogInformation("Processing compliance check event: {TransactionId}", complianceEvent.TransactionId);

            var webhookRequest = new TransactionEventWebhookRequest
            {
                EventType = "compliance_check_completed",
                TransactionId = complianceEvent.TransactionId,
                Status = complianceEvent.Passed ? "compliant" : "non_compliant",
                EventData = new Dictionary<string, object>
                {
                    ["passed"] = complianceEvent.Passed,
                    ["checks"] = complianceEvent.Checks,
                    ["riskScore"] = complianceEvent.RiskScore,
                    ["timestamp"] = complianceEvent.Timestamp
                }
            };

            await _processorService.HandleTransactionEventAsync(webhookRequest);
        }

        private async Task HandleSettlementRequest(string message)
        {
            var settlementEvent = JsonSerializer.Deserialize<SettlementRequestEvent>(message);
            if (settlementEvent == null) return;

            _logger.LogInformation("Processing settlement request: {RequestId}", settlementEvent.RequestId);

            // Create batch processing request from settlement data
            var batchRequest = new ProcessTransactionBatchRequest
            {
                Transactions = settlementEvent.Transactions.Select(t => new TransactionItem
                {
                    Id = t.Id,
                    Currency = t.Currency,
                    Amount = t.Amount,
                    Status = "pending"
                }).ToList(),
                ProcessingId = settlementEvent.RequestId,
                DryRun = false
            };

            await _processorService.ProcessTransactionBatchAsync(batchRequest);
        }
    }

    // Event models for message handling
    public class VaultTransferCreatedEvent
    {
        public string TransferId { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class BankTransferAckEvent
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? BankReference { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class ComplianceCheckEvent
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public List<string> Checks { get; set; } = new();
        public decimal RiskScore { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class SettlementRequestEvent
    {
        public string RequestId { get; set; } = string.Empty;
        public List<SettlementTransaction> Transactions { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public class SettlementTransaction
    {
        public string Id { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    }

    // Interface for message handling
    public interface IMessageHandler
    {
        Task HandleAsync(string topic, string message);
    }
}

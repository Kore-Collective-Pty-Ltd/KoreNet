using Microsoft.Extensions.Logging;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Prometheus;
using System;
using System.Diagnostics;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IBlockchainOrchestrationService
    {
        Task RecordPaymentOnBlockchainAsync(string paymentId, string sourceId, string targetId, decimal amount, string currency);
        Task RecordVaultOperationOnBlockchainAsync(string vaultId, string operationType, object operationData);
        Task BroadcastBlockchainEventAsync(string eventType, object eventData);
    }

    public class BlockchainOrchestrationService : IBlockchainOrchestrationService
    {
        private static readonly Counter OperationsTotal = Metrics
            .CreateCounter("korenet_orchestration_blockchain_operations_total", 
                "Total number of blockchain orchestration operations",
                new CounterConfiguration { LabelNames = new[] { "operation", "status" } });
        
        private static readonly Histogram OperationDuration = Metrics
            .CreateHistogram("korenet_orchestration_blockchain_duration_seconds", 
                "Duration of blockchain orchestration operations in seconds",
                new HistogramConfiguration { LabelNames = new[] { "operation" } });

        private readonly ILogger<BlockchainOrchestrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IProductionBlockchainService _blockchainService;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IMonitoringIntegrationService _monitoringService;

        public BlockchainOrchestrationService(
            ILogger<BlockchainOrchestrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IProductionBlockchainService blockchainService,
            INotificationOrchestrationService notificationService,
            IMonitoringIntegrationService monitoringService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _blockchainService = blockchainService;
            _notificationService = notificationService;
            _monitoringService = monitoringService;
        }

        public async Task RecordPaymentOnBlockchainAsync(string paymentId, string sourceId, string targetId, decimal amount, string currency)
        {
            using (OperationDuration.WithLabels("payment_recording").NewTimer())
            {
                try
                {
                    _logger.LogInformation("Recording payment on blockchain: {PaymentId}", paymentId);

                    await BroadcastBlockchainEventAsync("BLOCKCHAIN_PAYMENT_RECORDED", new { 
                        paymentId, 
                        sourceId, 
                        targetId, 
                        amount, 
                        currency,
                        blockchainTimestamp = DateTime.UtcNow
                    });

                    await _notificationService.NotifyBlockchainRecordingAsync(paymentId, "PAYMENT");

                    await _monitoringService.RecordBlockchainMetricAsync("blockchain_payment_recorded", 1, new { currency });

                    await _auditTrail.LogAsync("PaymentRecordedOnBlockchain", new { paymentId, sourceId, targetId, amount, currency });

                    OperationsTotal.WithLabels("payment_recording", "success").Inc();
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to record payment on blockchain: {PaymentId}", paymentId);
                    OperationsTotal.WithLabels("payment_recording", "failure").Inc();
                    throw;
                }
            }
        }

        public async Task RecordVaultOperationOnBlockchainAsync(string vaultId, string operationType, object operationData)
        {
            using (OperationDuration.WithLabels("vault_operation_recording").NewTimer())
            {
                try
                {
                    _logger.LogInformation("Recording vault operation on blockchain: {VaultId}, type {OperationType}", vaultId, operationType);

                    await BroadcastBlockchainEventAsync("BLOCKCHAIN_VAULT_OPERATION_RECORDED", new { 
                        vaultId, 
                        operationType, 
                        operationData,
                        blockchainTimestamp = DateTime.UtcNow
                    });

                    await _monitoringService.RecordBlockchainMetricAsync("blockchain_vault_operation_recorded", 1, new { operationType });

                    await _auditTrail.LogAsync("VaultOperationRecordedOnBlockchain", new { vaultId, operationType });

                    OperationsTotal.WithLabels("vault_operation_recording", "success").Inc();
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to record vault operation on blockchain: {VaultId}", vaultId);
                    OperationsTotal.WithLabels("vault_operation_recording", "failure").Inc();
                    throw;
                }
            }
        }

        public async Task BroadcastBlockchainEventAsync(string eventType, object eventData)
        {
            await _messageBus.PublishAsync("korenet.blockchain", new { EventType = eventType, Data = eventData, Timestamp = DateTime.UtcNow });
            
            await _auditTrail.LogAsync("BlockchainEventBroadcasted", new { eventType, eventData });
        }
    }
}

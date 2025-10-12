using Microsoft.Extensions.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IPaymentsOrchestrationService
    {
        Task<PaymentOperationResult> OrchestratePaymentAsync(string sourceVaultId, string targetAccountId, decimal amount, string currency);
        Task<PaymentOperationResult> OrchestrateSettlementAsync(string paymentId);
        Task BroadcastPaymentEventAsync(string eventType, object eventData);
    }

    public class PaymentsOrchestrationService : IPaymentsOrchestrationService
    {
        private readonly ILogger<PaymentsOrchestrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ISettlementRelayService _settlementRelay;
        private readonly IApprovalWorkflowService _approvalWorkflow;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly ICrossModuleValidationService _validationService;
        private readonly IBlockchainOrchestrationService _blockchainOrchestration;

        public PaymentsOrchestrationService(
            ILogger<PaymentsOrchestrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ISettlementRelayService settlementRelay,
            IApprovalWorkflowService approvalWorkflow,
            INotificationOrchestrationService notificationService,
            ICrossModuleValidationService validationService,
            IBlockchainOrchestrationService blockchainOrchestration)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _settlementRelay = settlementRelay;
            _approvalWorkflow = approvalWorkflow;
            _notificationService = notificationService;
            _validationService = validationService;
            _blockchainOrchestration = blockchainOrchestration;
        }

        public async Task<PaymentOperationResult> OrchestratePaymentAsync(string sourceVaultId, string targetAccountId, decimal amount, string currency)
        {
            try
            {
                _logger.LogInformation("Orchestrating payment: {SourceVaultId} -> {TargetAccountId}, {Amount} {Currency}", 
                    sourceVaultId, targetAccountId, amount, currency);

                var paymentKoreId = _koreIdService.GenerateTransactionKoreId();

                await _validationService.ValidatePaymentAsync(sourceVaultId, targetAccountId, amount, currency);

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:PAYMENT_INITIATION", new { paymentId = paymentKoreId, checkType = "PAYMENT_INITIATION", timestamp = DateTime.UtcNow }));

                var paymentRequest = new PaymentInitiationRequest
                {
                    ConsentId = paymentKoreId,
                    DebtorAccountId = sourceVaultId,
                    CreditorAccountId = targetAccountId,
                    Amount = amount,
                    Currency = currency
                };
                
                var approvalRequest = await _approvalWorkflow.InitiatePaymentApprovalAsync(paymentRequest, "system");
                var isApproved = await _approvalWorkflow.IsPaymentApprovedAsync(approvalRequest.RequestId);
                
                if (!isApproved)
                {
                    await _notificationService.NotifyPaymentRejectedAsync(paymentKoreId, "Payment not approved");
                    return new PaymentOperationResult { Success = false, PaymentId = paymentKoreId, Message = "Payment rejected" };
                }

                await _blockchainOrchestration.RecordPaymentOnBlockchainAsync(paymentKoreId, sourceVaultId, targetAccountId, amount, currency);

                await BroadcastPaymentEventAsync("PAYMENT_EXECUTED", new { 
                    paymentId = paymentKoreId, 
                    sourceVaultId, 
                    targetAccountId, 
                    amount, 
                    currency 
                });

                await _notificationService.NotifyPaymentCompletedAsync(paymentKoreId, amount, currency);

                await _auditTrail.LogAsync("PaymentOrchestrated", new { paymentKoreId, sourceVaultId, targetAccountId, amount, currency });

                return new PaymentOperationResult { Success = true, PaymentId = paymentKoreId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Payment orchestration failed");
                throw;
            }
        }

        public async Task<PaymentOperationResult> OrchestrateSettlementAsync(string paymentId)
        {
            try
            {
                _logger.LogInformation("Orchestrating settlement for payment {PaymentId}", paymentId);

                var settlementMessage = new SettlementMessage
                {
                    PaymentId = paymentId,
                    Type = "SETTLEMENT",
                    Region = "GLOBAL",
                    Timestamp = DateTime.UtcNow
                };

                await _settlementRelay.RelayMessageAsync(settlementMessage);

                await BroadcastPaymentEventAsync("PAYMENT_SETTLED", new { paymentId });

                await _notificationService.NotifySettlementCompletedAsync(paymentId);

                return new PaymentOperationResult { Success = true, PaymentId = paymentId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Settlement orchestration failed for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task BroadcastPaymentEventAsync(string eventType, object eventData)
        {
            await _messageBus.PublishAsync("korenet.payments", new { EventType = eventType, Data = eventData, Timestamp = DateTime.UtcNow });
            
            await _auditTrail.LogAsync("PaymentEventBroadcasted", new { eventType, eventData });
        }
    }

    public class PaymentOperationResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; }
        public string Message { get; set; }
    }
}

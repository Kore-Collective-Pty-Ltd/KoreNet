using Microsoft.Extensions.Logging;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using Prometheus;
using System;
using System.Diagnostics;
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
        private static readonly Counter OperationsTotal = Metrics
            .CreateCounter("korenet_orchestration_payments_operations_total", 
                "Total number of payment orchestration operations",
                new CounterConfiguration { LabelNames = new[] { "operation", "status" } });
        
        private static readonly Histogram OperationDuration = Metrics
            .CreateHistogram("korenet_orchestration_payments_duration_seconds", 
                "Duration of payment orchestration operations in seconds",
                new HistogramConfiguration { LabelNames = new[] { "operation" } });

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
            using (OperationDuration.WithLabels("payment_initiation").NewTimer())
            {
                try
                {
                    _logger.LogInformation("Orchestrating payment: {SourceVaultId} -> [REDACTED], {Amount} {Currency}", 
                        sourceVaultId, amount, currency);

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
                    
                    bool isApproved;
                    try
                    {
                        var approvalRequest = await _approvalWorkflow.InitiatePaymentApprovalAsync(paymentRequest, "system");
                        isApproved = await _approvalWorkflow.IsPaymentApprovedAsync(approvalRequest.RequestId);
                    }
                    catch (ApprovalRuleRequiredException)
                    {
                        await _notificationService.NotifyPaymentRejectedAsync(
                            paymentKoreId, "No delegated-authority rule covers this payment");
                        OperationsTotal.WithLabels("payment_initiation", "rejected").Inc();
                        return new PaymentOperationResult { Success = false, PaymentId = paymentKoreId,
                            Message = "Payment rejected: an approval rule is required" };
                    }
                    
                    if (!isApproved)
                    {
                        await _notificationService.NotifyPaymentRejectedAsync(paymentKoreId, "Payment not approved");
                        OperationsTotal.WithLabels("payment_initiation", "rejected").Inc();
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

                    OperationsTotal.WithLabels("payment_initiation", "success").Inc();
                    return new PaymentOperationResult { Success = true, PaymentId = paymentKoreId };
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Payment orchestration failed");
                    OperationsTotal.WithLabels("payment_initiation", "failure").Inc();
                    throw;
                }
            }
        }

        public async Task<PaymentOperationResult> OrchestrateSettlementAsync(string paymentId)
        {
            using (OperationDuration.WithLabels("payment_settlement").NewTimer())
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

                    OperationsTotal.WithLabels("payment_settlement", "success").Inc();
                    return new PaymentOperationResult { Success = true, PaymentId = paymentId };
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Settlement orchestration failed for {PaymentId}", paymentId);
                    OperationsTotal.WithLabels("payment_settlement", "failure").Inc();
                    throw;
                }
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

using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments.Adapters.Wise;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Payments
{
    public interface IPaymentService
    {
        Task<PaymentResult> ProcessPaymentAsync(PaymentRequest request, CancellationToken ct = default);
    }

    public sealed class PaymentService : IPaymentService
    {
        private readonly IPaymentGateway _stripeGateway;
        private readonly IWisePaymentsPort _wisePort;
        private readonly IGlobalPaymentEscrowOrchestrator _escrowOrchestrator;
        private readonly ILogger<PaymentService> _logger;

        public PaymentService(
            IPaymentGateway stripeGateway, 
            IWisePaymentsPort wisePort,
            IGlobalPaymentEscrowOrchestrator escrowOrchestrator,
            ILogger<PaymentService> logger)
        {
            _stripeGateway = stripeGateway;
            _wisePort = wisePort;
            _escrowOrchestrator = escrowOrchestrator;
            _logger = logger;
        }

        public async Task<PaymentResult> ProcessPaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0) return new PaymentResult(false, string.Empty, "Amount must be > 0");
            if (string.IsNullOrWhiteSpace(request.FromAccount) || string.IsNullOrWhiteSpace(request.ToAccount))
                return new PaymentResult(false, string.Empty, "Invalid account details");

            _logger.LogInformation("Creating escrow protection for payment: {Amount} {Currency} from {From} to {To}",
                request.Amount, request.Currency, request.FromAccount, request.ToAccount);

            var escrowRequest = new GlobalPaymentRequest
            {
                SourceAccount = request.FromAccount,
                DestinationAccount = request.ToAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                Purpose = request.Description ?? "Global payment",
                IsProduction = true
            };

            var escrowResult = await _escrowOrchestrator.ProcessPaymentWithEscrowAsync(escrowRequest, ct);
            
            if (!escrowResult.Success)
            {
                _logger.LogError("Escrow creation failed for payment: {Error}", escrowResult.ErrorMessage);
                return new PaymentResult(false, string.Empty, $"Escrow protection failed: {escrowResult.ErrorMessage}");
            }

            _logger.LogInformation("Escrow created successfully: {EscrowId}, proceeding with payment execution", escrowResult.EscrowId);

            PaymentResult paymentResult;
            switch (request.Method)
            {
                case PaymentMethod.StripeCard:
                    paymentResult = await _stripeGateway.ExecutePaymentAsync(request, ct);
                    break;
                case PaymentMethod.WiseGbp:
                case PaymentMethod.WiseEuroAccount:
                    paymentResult = await _wisePort.ExecuteWiseAsync(request, ct);
                    break;
                default:
                    return new PaymentResult(false, string.Empty, "Unsupported payment method");
            }

            if (paymentResult.Success)
            {
                var verificationResult = await _escrowOrchestrator.VerifyPaymentEscrowAsync(escrowResult.PaymentId, ct);
                _logger.LogInformation("Escrow verification completed: {Success}, Payment: {PaymentId}", 
                    verificationResult.Success, escrowResult.PaymentId);

                var broadcastResult = await _escrowOrchestrator.BroadcastPaymentToULLAsync(
                    escrowResult.PaymentId, 
                    escrowResult.EscrowId, 
                    ct);
                
                _logger.LogInformation("ULL broadcast completed: {Success}, BroadcastId: {BroadcastId}", 
                    broadcastResult.Success, broadcastResult.BroadcastId);
            }

            return paymentResult;
        }
    }
}

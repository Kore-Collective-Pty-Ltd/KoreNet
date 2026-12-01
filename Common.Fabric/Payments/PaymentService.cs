using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments.Adapters.AkoPay;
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
        private readonly IAkoPayPaymentsPort _akoPayPort;
        private readonly IGlobalPaymentEscrowOrchestrator _escrowOrchestrator;
        private readonly IComprehensiveSettlementOrchestrator _comprehensiveSettlementOrchestrator;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<PaymentService> _logger;

        public PaymentService(
            IPaymentGateway stripeGateway,
            IWisePaymentsPort wisePort,
            IAkoPayPaymentsPort akoPayPort,
            IGlobalPaymentEscrowOrchestrator escrowOrchestrator,
            IComprehensiveSettlementOrchestrator comprehensiveSettlementOrchestrator,
            IKoreIdService koreIdService,
            ILogger<PaymentService> logger)
        {
            _stripeGateway = stripeGateway;
            _wisePort = wisePort;
            _akoPayPort = akoPayPort;
            _escrowOrchestrator = escrowOrchestrator;
            _comprehensiveSettlementOrchestrator = comprehensiveSettlementOrchestrator;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public async Task<PaymentResult> ProcessPaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0) return new PaymentResult(false, string.Empty, "Amount must be > 0");
            if (string.IsNullOrWhiteSpace(request.FromAccount) || string.IsNullOrWhiteSpace(request.ToAccount))
                return new PaymentResult(false, string.Empty, "Invalid account details");

            _logger.LogInformation("Processing comprehensive settlement for global payment: {Amount} {Currency} from {From} to {To}",
                request.Amount, request.Currency, request.FromAccount, request.ToAccount);

            var dealRequest = new GlobalDealRequest
            {
                SourceAccount = request.FromAccount,
                DestinationAccount = request.ToAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                Purpose = request.Description ?? "Global payment"
            };

            var comprehensiveResult = await _comprehensiveSettlementOrchestrator.ProcessGlobalDealAsync(dealRequest, ct);

            if (!comprehensiveResult.Success)
            {
                _logger.LogError("Comprehensive settlement failed for payment: {Error}", comprehensiveResult.ErrorMessage);
                return new PaymentResult(false, string.Empty, $"Comprehensive settlement failed: {comprehensiveResult.ErrorMessage}");
            }

            _logger.LogInformation(
                "Comprehensive settlement completed: DealId={DealId}, EscrowId={EscrowId}, VerificationId={VerificationId}, " +
                "KIPResyncId={KIPResyncId}, ITTResyncId={ITTResyncId}, ReleaseId={ReleaseId}, DualPostingId={DualPostingId}, " +
                "AuditPackId={AuditPackId}, PDFDocumentId={PDFDocumentId}, UniversalVisibility={UniversalVisibility}",
                comprehensiveResult.DealId, comprehensiveResult.EscrowId, comprehensiveResult.VerificationId,
                comprehensiveResult.KIPResyncId, comprehensiveResult.ITTResyncId, comprehensiveResult.ReleaseId,
                comprehensiveResult.DualPostingId, comprehensiveResult.AuditPackId, comprehensiveResult.PDFDocumentId,
                comprehensiveResult.UniversalVisibility);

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
                case PaymentMethod.AkoPayPayout:
                    paymentResult = await _akoPayPort.ExecutePayoutAsync(new Adapters.AkoPay.AkoPayPayoutRequest(
                        Reference: request.Trn ?? _koreIdService.GenerateOperationalKoreId("PAYMENT-AKO", request.Currency),
                        Amount: request.Amount,
                        Currency: request.Currency,
                        Destination: new Adapters.AkoPay.AkoPayDestination(
                            Type: "bank_transfer",
                            Account: request.ToAccount,
                            AccountName: request.Description),
                        Description: request.Description,
                        IdempotencyKey: request.Uetr,
                        Uetr: request.Uetr), ct);
                    break;
                default:
                    return new PaymentResult(false, string.Empty, "Unsupported payment method");
            }

            _logger.LogInformation("Payment gateway execution completed: {Success}, Method: {Method}",
                paymentResult.Success, request.Method);

            return paymentResult;
        }
    }
}

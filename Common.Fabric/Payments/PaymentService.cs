using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Payments.Adapters.Wise;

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

        public PaymentService(IPaymentGateway stripeGateway, IWisePaymentsPort wisePort)
        {
            _stripeGateway = stripeGateway;
            _wisePort = wisePort;
        }

        public async Task<PaymentResult> ProcessPaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0) return new PaymentResult(false, string.Empty, "Amount must be > 0");
            if (string.IsNullOrWhiteSpace(request.FromAccount) || string.IsNullOrWhiteSpace(request.ToAccount))
                return new PaymentResult(false, string.Empty, "Invalid account details");

            switch (request.Method)
            {
                case PaymentMethod.StripeCard:
                    return await _stripeGateway.ExecutePaymentAsync(request, ct);
                case PaymentMethod.WiseGbp:
                case PaymentMethod.WiseEuroAccount:
                    return await _wisePort.ExecuteWiseAsync(request, ct);
                default:
                    return new PaymentResult(false, string.Empty, "Unsupported payment method");
            }
        }
    }
}

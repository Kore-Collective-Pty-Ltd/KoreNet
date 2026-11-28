using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments.Adapters.AkoPay
{
    /// <summary>
    /// IPaymentGateway adapter that routes PaymentMethod.AkoPayPayout requests
    /// through the full AkoPay port.
    /// </summary>
    public sealed class AkoPayPaymentGateway : IPaymentGateway
    {
        private readonly IAkoPayPaymentsPort _port;

        public AkoPayPaymentGateway(IAkoPayPaymentsPort port)
        {
            _port = port;
        }

        public async Task<PaymentResult> ExecutePaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method != PaymentMethod.AkoPayPayout)
            {
                return new PaymentResult(false, string.Empty, "Invalid method for AkoPay", "AkoPay");
            }

            var payout = new AkoPayPayoutRequest(
                Reference: request.Trn ?? $"KORE-AKO-{request.Uetr ?? System.Guid.NewGuid().ToString("N")[..12]}",
                Amount: request.Amount,
                Currency: request.Currency,
                Destination: new AkoPayDestination(
                    Type: "bank_transfer",
                    Account: request.ToAccount,
                    AccountName: request.Description),
                Description: request.Description,
                IdempotencyKey: request.Uetr,
                Uetr: request.Uetr);

            return await _port.ExecutePayoutAsync(payout, ct);
        }
    }
}

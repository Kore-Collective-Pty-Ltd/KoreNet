using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services;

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
                // Canonical KoreID via the spec-compliant generator — never a
                // hand-built 'KORE-<PREFIX>-' id (off-spec minter ratchet).
                Reference: request.Trn ?? KoreIdService.OperationalKoreId("AKO", request.Currency),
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

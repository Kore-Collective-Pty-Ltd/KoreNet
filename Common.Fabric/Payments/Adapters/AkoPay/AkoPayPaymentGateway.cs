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
        private readonly IKoreIdService _koreIdService;

        public AkoPayPaymentGateway(IAkoPayPaymentsPort port, IKoreIdService koreIdService)
        {
            _port = port;
            _koreIdService = koreIdService;
        }

        public async Task<PaymentResult> ExecutePaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method != PaymentMethod.AkoPayPayout)
            {
                return new PaymentResult(false, string.Empty, "Invalid method for AkoPay", "AkoPay");
            }

            var payout = new AkoPayPayoutRequest(
                // Off-spec hand-built "KORE-..." ids are never minted here; the
                // canonical KoreIdService produces the reference fallback.
                Reference: request.Trn ?? _koreIdService.GenerateOperationalKoreId("AKO", request.Currency ?? "USD"),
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

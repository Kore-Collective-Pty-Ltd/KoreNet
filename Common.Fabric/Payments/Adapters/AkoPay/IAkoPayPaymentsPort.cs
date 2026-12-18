using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments.Adapters.AkoPay
{
    /// <summary>
    /// Full-capability port to the AkoPay payment rail.
    /// Covers the KoreNet -> AkoPay outbound leg (payouts, status, receipts,
    /// beneficiary validation, balance) and the AkoPay -> KoreNet inbound leg
    /// (webhook signature verification + event normalization).
    /// </summary>
    public interface IAkoPayPaymentsPort
    {
        Task<PaymentResult> ExecutePayoutAsync(AkoPayPayoutRequest request, CancellationToken ct = default);

        Task<PaymentResult> GetPayoutStatusAsync(string paymentId, CancellationToken ct = default);

        Task<PaymentResult> CaptureReceiptAsync(string paymentId, CancellationToken ct = default);

        Task<PaymentResult> ValidateBeneficiaryAsync(string account, string? bankCode, string? branch, CancellationToken ct = default);

        Task<PaymentResult> GetBalanceAsync(string? currency = null, CancellationToken ct = default);

        /// <summary>
        /// Verify an inbound AkoPay webhook signature (HMAC-SHA256 hex over the
        /// raw body). Fail-closed: returns false when no secret is configured.
        /// </summary>
        bool VerifyWebhookSignature(string rawBody, string signature);

        /// <summary>Normalize a verified raw callback body into an event.</summary>
        AkoPayWebhookEvent NormalizeWebhookEvent(string rawBody);
    }
}

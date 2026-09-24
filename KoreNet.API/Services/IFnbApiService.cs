using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IFnbApiService
    {
        Task<FnbTransferResult> TransferFromVaultToAccountAsync(FnbVaultToAccountRequest request);
        Task<FnbTransferResult> TransferBetweenAccountsAsync(FnbAccountToAccountRequest request);
        Task<FnbIso20022InitiationResult> SubmitCrossBorderPain001Async(FnbIso20022InitiationRequest request, CancellationToken ct = default);
        Task<IReadOnlyList<FnbIso20022InboundAckRequest>> PollCrossBorderStatusesAsync(string uetr, string? fnbPaymentId, CancellationToken ct = default);

        Task<FnbPaymentResult> SubmitRtcPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default);

        Task<FnbPaymentResult> SubmitImmediatePaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default);

        Task<FnbPaymentResult> SubmitEftPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default);

        Task<FnbPaymentResult> GetPaymentStatusAsync(string instructionId, CancellationToken cancellationToken = default);

        Task<FnbPaymentResult> GetPaymentHistoryAsync(
            string? accountNumber,
            DateTime? from,
            DateTime? to,
            CancellationToken cancellationToken = default);
    }
}

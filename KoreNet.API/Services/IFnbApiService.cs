using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IFnbApiService
    {
        Task<FnbTransferResult> TransferFromVaultToAccountAsync(FnbVaultToAccountRequest request);
        Task<FnbTransferResult> TransferBetweenAccountsAsync(FnbAccountToAccountRequest request);
        Task<FnbIso20022InitiationResult> SubmitCrossBorderPain001Async(FnbIso20022InitiationRequest request, CancellationToken ct = default);
        Task<IReadOnlyList<FnbIso20022InboundAckRequest>> PollCrossBorderStatusesAsync(string uetr, string? fnbPaymentId, CancellationToken ct = default);
    }
}

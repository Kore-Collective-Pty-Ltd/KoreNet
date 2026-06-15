using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface ITymebankApiService
    {
        Task<TymebankTransferResult> TransferFromVaultToAccountAsync(TymebankVaultToAccountRequest request);
    }
}

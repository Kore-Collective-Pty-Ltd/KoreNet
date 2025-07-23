using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IFnbApiService
    {
        Task<FnbTransferResult> TransferFromVaultToAccountAsync(FnbVaultToAccountRequest request);
    }
}

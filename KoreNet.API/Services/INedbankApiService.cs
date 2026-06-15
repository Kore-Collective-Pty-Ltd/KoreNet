using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface INedbankApiService
    {
        Task<NedbankTransferResult> TransferFromVaultToAccountAsync(NedbankVaultToAccountRequest request);
    }
}

using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IStanlibApiService
    {
        Task<StanlibTransferResult> TransferFromVaultToAccountAsync(StanlibVaultToAccountRequest request);
    }
}

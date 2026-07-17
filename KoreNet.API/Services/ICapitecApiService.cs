using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface ICapitecApiService
    {
        Task<CapitecTransferResult> TransferFromVaultToAccountAsync(CapitecVaultToAccountRequest request);
    }
}

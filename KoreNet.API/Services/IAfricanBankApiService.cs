using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IAfricanBankApiService
    {
        Task<AfricanBankTransferResult> TransferFromVaultToAccountAsync(AfricanBankVaultToAccountRequest request);
    }
}

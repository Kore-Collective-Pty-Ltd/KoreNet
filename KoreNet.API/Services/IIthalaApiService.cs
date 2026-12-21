using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IIthalaApiService
    {
        Task<IthalaTransferResult> TransferFromVaultToAccountAsync(IthalaVaultToAccountRequest request);
    }
}

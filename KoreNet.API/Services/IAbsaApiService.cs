using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IAbsaApiService
    {
        Task<string> GetAccessTokenAsync();
        Task<AbsaTransferResult> TransferFromVaultToAccountAsync(AbsaVaultToAccountRequest request);
    }
}

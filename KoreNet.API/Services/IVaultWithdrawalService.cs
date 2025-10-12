using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IVaultWithdrawalService
    {
        Task<VaultWithdrawalResult> ExecuteWithdrawalAsync(
            string vaultId, 
            decimal amount, 
            string currency, 
            string beneficiaryAccount, 
            string beneficiaryName,
            string reference);
    }
}

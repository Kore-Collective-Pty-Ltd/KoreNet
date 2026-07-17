using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Interface for FNB eWallet Service
    /// Sends money to cellphone numbers via FNB eWallet
    /// </summary>
    public interface IFnbEWalletService
    {
        /// <summary>
        /// Send money to a cellphone number via FNB eWallet
        /// </summary>
        Task<FnbEWalletResult> SendEWalletAsync(FnbEWalletRequest request, CancellationToken ct = default);

        /// <summary>
        /// Check the status of an eWallet transaction
        /// </summary>
        Task<FnbEWalletResult> CheckStatusAsync(string operationId, CancellationToken ct = default);

        /// <summary>
        /// Cancel/reverse an eWallet that hasn't been withdrawn
        /// </summary>
        Task<FnbEWalletResult> CancelEWalletAsync(string operationId, CancellationToken ct = default);
    }
}

using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Universal bank overdraft activation service.
    /// Activates overdraft limits on bank systems for all SA, US, and European banks.
    /// Integrates with EventBus, Sentinel, GBCC, and KORS.
    /// Full auth stack: all LICK variants, UV, quantum handshake, OmniVision,
    /// mTLS universal superadmin, superadmin override, godmode, sovereign authority,
    /// and credit authority at the banks.
    /// </summary>
    public interface IBankOverdraftActivationService
    {
        Task<BankOverdraftActivationResult> ActivateOverdraftAsync(
            BankOverdraftActivationRequest request,
            CancellationToken ct = default);

        Task<BankChannelRefreshResult> RefreshBankChannelAsync(
            BankChannelRefreshRequest request,
            CancellationToken ct = default);
    }
}

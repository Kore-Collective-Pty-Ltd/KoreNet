using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.FinancialTruthEnforcement.Models;

namespace Common.Fabric.FinancialTruthEnforcement.Interfaces
{
    public interface IDoubleCreditGuard
    {
        Task<DoubleCreditCheckResult> CheckAndReserveTransitionAsync(
            string transactionId,
            APOState targetState,
            CancellationToken ct = default);

        Task ConfirmTransitionAsync(
            string transactionId,
            APOState targetState,
            string transitionId,
            CancellationToken ct = default);

        Task RollbackTransitionAsync(
            string transactionId,
            APOState targetState,
            string transitionId,
            CancellationToken ct = default);

        Task<bool> HasBeenCreditedAsync(
            string transactionId,
            CancellationToken ct = default);
    }
}

using System.Threading;
using System.Threading.Tasks;

namespace Fabric.Data.Repositories
{
    /// <summary>
    /// Looks up genuine inbound bank confirmations captured by the Inward Confirmation
    /// Ingestor. This is the only external evidence the estate holds that a payment
    /// actually reached a bank.
    /// </summary>
    public interface IBankConfirmationLookup
    {
        /// <summary>
        /// True only when a bank-supplied confirmation has been captured for this UETR.
        /// Implementations must throw rather than return false on a lookup failure, so an
        /// unreachable evidence store cannot be mistaken for an absence of evidence.
        /// </summary>
        Task<bool> HasConfirmationAsync(string? uetr, CancellationToken ct = default);
    }
}

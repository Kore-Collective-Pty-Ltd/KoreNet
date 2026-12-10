using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Coordination
{
    /// <summary>
    /// Backend contract for fencing-token leader leases. Implementations must
    /// make the epoch check atomic at the store — the store is the fence, not
    /// the caller.
    /// </summary>
    public interface ILeaderLeaseStore
    {
        /// <summary>
        /// Acquire or renew-in-place <paramref name="name"/> for
        /// <paramref name="holder"/>. Returns the lease (with its new epoch) on
        /// success, <c>null</c> when a different live holder owns it.
        /// </summary>
        Task<LeaderLease?> TryAcquireAsync(
            string name, string holder, TimeSpan ttl,
            CancellationToken cancellationToken = default);

        /// <summary>
        /// Extend <paramref name="lease"/> iff the stored epoch still equals the
        /// presented epoch — the fencing check. <c>null</c> means the lease was
        /// lost (fenced) and the caller must stop leader-only work.
        /// </summary>
        Task<LeaderLease?> RenewAsync(
            LeaderLease lease, TimeSpan ttl,
            CancellationToken cancellationToken = default);

        /// <summary>
        /// Best-effort release, conditional on holder + epoch so a stale holder
        /// cannot delete a successor's lease.
        /// </summary>
        Task ReleaseAsync(
            LeaderLease lease, CancellationToken cancellationToken = default);

        Task<LeaderLease?> CurrentAsync(
            string name, CancellationToken cancellationToken = default);
    }
}
